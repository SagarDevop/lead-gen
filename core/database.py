"""SQLite database layer with strict per-client data isolation."""

import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

APP_DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.abspath(".")), "XwakedLeadGen")
os.makedirs(APP_DATA_DIR, exist_ok=True)
DEFAULT_DB_PATH = os.path.join(APP_DATA_DIR, "leads.db")
WHATSAPP_SESSION_DIR = os.path.join(APP_DATA_DIR, "whatsapp_session")
os.makedirs(WHATSAPP_SESSION_DIR, exist_ok=True)


class Database:
    """Thread-safe SQLite repository enforcing strict client_id workspace isolation."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.init_schema()
        self.seed_initial_clients()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_schema(self) -> None:
        conn = self.get_connection()
        cur = conn.cursor()

        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT NOT NULL,
                brand_name TEXT NOT NULL,
                business_category TEXT DEFAULT '',
                description TEXT DEFAULT '',
                location TEXT DEFAULT '',
                contact_details TEXT DEFAULT '',
                logo_path TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS audiences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, name),
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS scraping_keywords (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                audience_id INTEGER,
                keyword TEXT NOT NULL,
                default_location TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, keyword),
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                FOREIGN KEY (audience_id) REFERENCES audiences(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                audience_id INTEGER,
                name TEXT NOT NULL,
                business_name TEXT DEFAULT '',
                category TEXT DEFAULT '',
                city TEXT DEFAULT '',
                address TEXT DEFAULT '',
                phone TEXT NOT NULL,
                email TEXT DEFAULT '',
                website TEXT DEFAULT '',
                rating TEXT DEFAULT 'N/A',
                reviews TEXT DEFAULT '0',
                lead_tag TEXT DEFAULT '',
                source TEXT DEFAULT 'Google Maps',
                whatsapp_status TEXT DEFAULT 'Pending',
                email_status TEXT DEFAULT 'Pending',
                notes TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, phone),
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                FOREIGN KEY (audience_id) REFERENCES audiences(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                audience_id INTEGER,
                name TEXT NOT NULL,
                channel TEXT DEFAULT 'whatsapp',
                body TEXT NOT NULL,
                is_ai_assisted INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, name),
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                FOREIGN KEY (audience_id) REFERENCES audiences(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                audience_id INTEGER,
                template_id INTEGER,
                name TEXT NOT NULL,
                target_location TEXT DEFAULT '',
                message_template_snapshot TEXT NOT NULL,
                status TEXT DEFAULT 'Draft',
                total_contacts INTEGER DEFAULT 0,
                sent_count INTEGER DEFAULT 0,
                replied_count INTEGER DEFAULT 0,
                failed_count INTEGER DEFAULT 0,
                approved_at DATETIME,
                started_at DATETIME,
                completed_at DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                FOREIGN KEY (audience_id) REFERENCES audiences(id) ON DELETE SET NULL,
                FOREIGN KEY (template_id) REFERENCES templates(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS campaign_recipients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id INTEGER NOT NULL,
                contact_id INTEGER NOT NULL,
                rendered_message TEXT NOT NULL,
                is_custom_edited INTEGER DEFAULT 0,
                is_approved INTEGER DEFAULT 1,
                status TEXT DEFAULT 'Pending',
                error_message TEXT DEFAULT '',
                sent_at DATETIME,
                UNIQUE(campaign_id, contact_id),
                FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE,
                FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS message_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                contact_id INTEGER NOT NULL,
                campaign_id INTEGER,
                channel TEXT DEFAULT 'whatsapp',
                direction TEXT DEFAULT 'outbound',
                message_body TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE,
                FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                contact_id INTEGER,
                title TEXT NOT NULL,
                scheduled_at DATETIME NOT NULL,
                location_or_link TEXT DEFAULT '',
                status TEXT DEFAULT 'Scheduled',
                notes TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """
        )

        defaults = {
            "anti_ban_min_delay": "6",
            "anti_ban_max_delay": "10",
            "whatsapp_session_dir": WHATSAPP_SESSION_DIR,
            "last_active_client_id": "",
        }
        for k, v in defaults.items():
            cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

        conn.commit()
        conn.close()

    def seed_initial_clients(self) -> None:
        """Seeds ZENVORO Wellness and Siddhi Paint Service only when clients table is empty."""
        conn = self.get_connection()
        cur = conn.cursor()
        count = cur.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
        conn.close()
        if count > 0:
            return

        # 1. ZENVORO Wellness
        zenvoro_id = self.create_client(
            client_name="ZENVORO Wellness",
            brand_name="ZENVORO",
            business_category="Wellness & Ayurveda",
            description="Wellness products and partnerships with Ayurvedic doctors, clinics, gyms, and fitness professionals.",
            location="India",
            contact_details="",
        )
        for aud in ["Ayurvedic Doctors", "Clinics", "Gyms", "Fitness Professionals", "Wellness Products"]:
            self.add_audience(zenvoro_id, aud)
        for kw in ["Ayurvedic doctor", "Wellness clinic", "Gym", "Fitness center"]:
            self.add_keyword(zenvoro_id, kw)
        self.create_template(
            client_id=zenvoro_id,
            name="Wellness Partner Intro",
            body=(
                "Hi {{name}},\n\n"
                "Greetings from {{brand_name}}!\n\n"
                "We noticed {{business_name}} in {{city}} and would love to explore a wellness partnership with you.\n\n"
                "Regards,\nTeam {{brand_name}}"
            ),
        )

        # 2. Siddhi Paint Service
        siddhi_id = self.create_client(
            client_name="Siddhi Paint Service",
            brand_name="Siddhi Paint Service",
            business_category="Painting & Finishing Services",
            description="Professional residential and commercial painting and finishing solutions.",
            location="India",
            contact_details="",
        )
        for aud in ["Architects", "Interior Designers", "Contractors", "Builders", "Property Owners"]:
            self.add_audience(siddhi_id, aud)
        for kw in ["Architect", "Interior designer", "Building contractor", "Real estate builder"]:
            self.add_keyword(siddhi_id, kw)
        self.create_template(
            client_id=siddhi_id,
            name="Standard Business Outreach",
            body=(
                "Hi Sir,\n\n"
                "Greetings from {{brand_name}}!\n\n"
                "We provide professional painting solutions and would love to connect with you for potential business opportunities.\n\n"
                "Regards,\nTeam {{brand_name}}"
            ),
        )

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    def get_setting(self, key: str, default: str = "") -> str:
        conn = self.get_connection()
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        conn.close()
        return row["value"] if row and row["value"] is not None else default

    def set_setting(self, key: str, value: str) -> None:
        conn = self.get_connection()
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Clients
    # ------------------------------------------------------------------
    def create_client(
        self,
        client_name: str,
        brand_name: str = "",
        business_category: str = "",
        description: str = "",
        location: str = "",
        contact_details: str = "",
        logo_path: str = "",
    ) -> int:
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO clients (client_name, brand_name, business_category, description, location, contact_details, logo_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                client_name.strip(),
                (brand_name or client_name).strip(),
                business_category.strip(),
                description.strip(),
                location.strip(),
                contact_details.strip(),
                logo_path.strip(),
            ),
        )
        client_id = cur.lastrowid
        conn.commit()
        conn.close()
        return client_id

    def get_clients(self) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        rows = conn.execute("SELECT * FROM clients ORDER BY id ASC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_client(self, client_id: int) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        conn.close()
        return dict(row) if row else None

    def update_client(
        self,
        client_id: int,
        client_name: str,
        brand_name: str,
        business_category: str = "",
        description: str = "",
        location: str = "",
        contact_details: str = "",
        logo_path: str = "",
    ) -> None:
        conn = self.get_connection()
        conn.execute(
            """
            UPDATE clients
            SET client_name = ?, brand_name = ?, business_category = ?, description = ?,
                location = ?, contact_details = ?, logo_path = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                client_name.strip(),
                (brand_name or client_name).strip(),
                business_category.strip(),
                description.strip(),
                location.strip(),
                contact_details.strip(),
                logo_path.strip(),
                client_id,
            ),
        )
        conn.commit()
        conn.close()

    def delete_client(self, client_id: int) -> None:
        conn = self.get_connection()
        conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Audiences & Scraping Keywords (Per-Client)
    # ------------------------------------------------------------------
    def add_audience(self, client_id: int, name: str, description: str = "") -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Audience name cannot be empty.")
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT OR IGNORE INTO audiences (client_id, name, description) VALUES (?, ?, ?)",
            (client_id, clean_name, description.strip()),
        )
        conn.commit()
        row = cur.execute(
            "SELECT id FROM audiences WHERE client_id = ? AND name = ?",
            (client_id, clean_name),
        ).fetchone()
        conn.close()
        return row["id"]

    def get_audiences(self, client_id: int) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        rows = conn.execute(
            "SELECT * FROM audiences WHERE client_id = ? ORDER BY name ASC",
            (client_id,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def delete_audience(self, client_id: int, audience_id: int) -> None:
        conn = self.get_connection()
        conn.execute("DELETE FROM audiences WHERE id = ? AND client_id = ?", (audience_id, client_id))
        conn.commit()
        conn.close()

    def add_keyword(
        self,
        client_id: int,
        keyword: str,
        audience_id: Optional[int] = None,
        default_location: str = "",
    ) -> int:
        clean_kw = keyword.strip()
        if not clean_kw:
            raise ValueError("Keyword cannot be empty.")
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT OR IGNORE INTO scraping_keywords (client_id, audience_id, keyword, default_location)
            VALUES (?, ?, ?, ?)
            """,
            (client_id, audience_id, clean_kw, default_location.strip()),
        )
        conn.commit()
        row = cur.execute(
            "SELECT id FROM scraping_keywords WHERE client_id = ? AND keyword = ?",
            (client_id, clean_kw),
        ).fetchone()
        conn.close()
        return row["id"]

    def get_keywords(self, client_id: int) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        rows = conn.execute(
            """
            SELECT k.*, a.name AS audience_name
            FROM scraping_keywords k
            LEFT JOIN audiences a ON k.audience_id = a.id
            WHERE k.client_id = ?
            ORDER BY k.id DESC
            """,
            (client_id,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def delete_keyword(self, client_id: int, keyword_id: int) -> None:
        conn = self.get_connection()
        conn.execute(
            "DELETE FROM scraping_keywords WHERE id = ? AND client_id = ?",
            (keyword_id, client_id),
        )
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Contacts (Strictly Isolated by client_id)
    # ------------------------------------------------------------------
    def add_contact(self, client_id: int, contact: Dict[str, Any]) -> Tuple[bool, int]:
        """Inserts a contact for a specific client. Deduplicates by (client_id, phone)."""
        phone = str(contact.get("phone", "")).strip()
        if not phone:
            return False, 0

        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT OR IGNORE INTO contacts (
                client_id, audience_id, name, business_name, category, city, address,
                phone, email, website, rating, reviews, lead_tag, source,
                whatsapp_status, email_status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                client_id,
                contact.get("audience_id"),
                contact.get("name", "").strip() or "Unknown",
                contact.get("business_name", contact.get("name", "")).strip(),
                contact.get("category", "").strip(),
                contact.get("city", "").strip(),
                contact.get("address", "").strip(),
                phone,
                contact.get("email", "").strip(),
                contact.get("website", "").strip(),
                str(contact.get("rating", "N/A")),
                str(contact.get("reviews", "0")),
                contact.get("lead_tag", contact.get("tag", "")).strip(),
                contact.get("source", "Google Maps"),
                contact.get("whatsapp_status", "Pending"),
                contact.get("email_status", "Pending"),
                contact.get("notes", ""),
            ),
        )
        inserted = cur.rowcount > 0
        contact_id = cur.lastrowid
        if not inserted:
            row = cur.execute(
                "SELECT id FROM contacts WHERE client_id = ? AND phone = ?",
                (client_id, phone),
            ).fetchone()
            contact_id = row["id"] if row else 0
        conn.commit()
        conn.close()
        return inserted, contact_id

    def add_contacts_bulk(self, client_id: int, contacts: List[Dict[str, Any]]) -> int:
        added = 0
        for c in contacts:
            inserted, _ = self.add_contact(client_id, c)
            if inserted:
                added += 1
        return added

    def get_contacts(
        self,
        client_id: int,
        audience_id: Optional[int] = None,
        search: str = "",
        status_filter: str = "",
    ) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        query = """
            SELECT c.*, COALESCE(a.name, '') AS audience_name
            FROM contacts c
            LEFT JOIN audiences a ON c.audience_id = a.id
            WHERE c.client_id = ?
        """
        params: List[Any] = [client_id]

        if audience_id is not None:
            query += " AND c.audience_id = ?"
            params.append(audience_id)

        if status_filter and status_filter != "All":
            query += " AND LOWER(c.whatsapp_status) LIKE ?"
            params.append(f"%{status_filter.lower()}%")

        if search.strip():
            term = f"%{search.strip().lower()}%"
            query += """
                AND (
                    LOWER(c.name) LIKE ?
                    OR LOWER(c.business_name) LIKE ?
                    OR LOWER(c.category) LIKE ?
                    OR LOWER(c.city) LIKE ?
                    OR LOWER(c.phone) LIKE ?
                    OR LOWER(c.email) LIKE ?
                )
            """
            params.extend([term, term, term, term, term, term])

        query += " ORDER BY c.id DESC"
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_contact(self, client_id: int, contact_id: int) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        row = conn.execute(
            """
            SELECT c.*, COALESCE(a.name, '') AS audience_name
            FROM contacts c
            LEFT JOIN audiences a ON c.audience_id = a.id
            WHERE c.id = ? AND c.client_id = ?
            """,
            (contact_id, client_id),
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def update_contact(self, client_id: int, contact_id: int, fields: Dict[str, Any]) -> None:
        allowed = [
            "audience_id", "name", "business_name", "category", "city", "address",
            "phone", "email", "website", "whatsapp_status", "email_status", "notes",
        ]
        updates = []
        params = []
        for col in allowed:
            if col in fields:
                updates.append(f"{col} = ?")
                params.append(fields[col])
        if not updates:
            return
        params.extend([contact_id, client_id])
        conn = self.get_connection()
        conn.execute(
            f"UPDATE contacts SET {', '.join(updates)} WHERE id = ? AND client_id = ?",
            params,
        )
        conn.commit()
        conn.close()

    def delete_contact(self, client_id: int, contact_id: int) -> None:
        conn = self.get_connection()
        conn.execute("DELETE FROM contacts WHERE id = ? AND client_id = ?", (contact_id, client_id))
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Message Templates (Unlimited per Client, Never Forced)
    # ------------------------------------------------------------------
    def create_template(
        self,
        client_id: int,
        name: str,
        body: str,
        audience_id: Optional[int] = None,
        channel: str = "whatsapp",
        is_ai_assisted: int = 0,
    ) -> int:
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO templates (client_id, audience_id, name, channel, body, is_ai_assisted)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (client_id, audience_id, name.strip(), channel, body, is_ai_assisted),
        )
        template_id = cur.lastrowid
        conn.commit()
        conn.close()
        return template_id

    def get_templates(self, client_id: int, audience_id: Optional[int] = None) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        if audience_id is not None:
            rows = conn.execute(
                """
                SELECT t.*, COALESCE(a.name, 'All Audiences') AS audience_name
                FROM templates t
                LEFT JOIN audiences a ON t.audience_id = a.id
                WHERE t.client_id = ? AND (t.audience_id = ? OR t.audience_id IS NULL)
                ORDER BY t.updated_at DESC, t.id DESC
                """,
                (client_id, audience_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT t.*, COALESCE(a.name, 'All Audiences') AS audience_name
                FROM templates t
                LEFT JOIN audiences a ON t.audience_id = a.id
                WHERE t.client_id = ?
                ORDER BY t.updated_at DESC, t.id DESC
                """,
                (client_id,),
            ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_template(self, client_id: int, template_id: int) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        row = conn.execute(
            "SELECT * FROM templates WHERE id = ? AND client_id = ?",
            (template_id, client_id),
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def update_template(
        self,
        client_id: int,
        template_id: int,
        name: str,
        body: str,
        audience_id: Optional[int] = None,
    ) -> None:
        conn = self.get_connection()
        conn.execute(
            """
            UPDATE templates
            SET name = ?, body = ?, audience_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND client_id = ?
            """,
            (name.strip(), body, audience_id, template_id, client_id),
        )
        conn.commit()
        conn.close()

    def rename_template(self, client_id: int, template_id: int, new_name: str) -> None:
        conn = self.get_connection()
        conn.execute(
            "UPDATE templates SET name = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND client_id = ?",
            (new_name.strip(), template_id, client_id),
        )
        conn.commit()
        conn.close()

    def duplicate_template(self, client_id: int, template_id: int) -> Optional[int]:
        orig = self.get_template(client_id, template_id)
        if not orig:
            return None
        base_name = f"{orig['name']} (Copy)"
        candidate = base_name
        idx = 2
        existing = {t["name"] for t in self.get_templates(client_id)}
        while candidate in existing:
            candidate = f"{orig['name']} (Copy {idx})"
            idx += 1
        return self.create_template(
            client_id=client_id,
            name=candidate,
            body=orig["body"],
            audience_id=orig.get("audience_id"),
            channel=orig.get("channel", "whatsapp"),
            is_ai_assisted=orig.get("is_ai_assisted", 0),
        )

    def delete_template(self, client_id: int, template_id: int) -> None:
        conn = self.get_connection()
        conn.execute("DELETE FROM templates WHERE id = ? AND client_id = ?", (template_id, client_id))
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Campaigns & Non-Destructive Snapshots
    # ------------------------------------------------------------------
    def create_campaign(
        self,
        client_id: int,
        name: str,
        message_template_snapshot: str,
        audience_id: Optional[int] = None,
        template_id: Optional[int] = None,
        target_location: str = "",
    ) -> int:
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO campaigns (
                client_id, audience_id, template_id, name, target_location,
                message_template_snapshot, status
            ) VALUES (?, ?, ?, ?, ?, ?, 'Draft')
            """,
            (
                client_id,
                audience_id,
                template_id,
                name.strip(),
                target_location.strip(),
                message_template_snapshot,
            ),
        )
        campaign_id = cur.lastrowid
        conn.commit()
        conn.close()
        return campaign_id

    def set_campaign_recipients(
        self,
        campaign_id: int,
        recipients: List[Dict[str, Any]],
    ) -> None:
        """Replaces draft recipients for a campaign with rendered per-contact messages."""
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM campaign_recipients WHERE campaign_id = ?", (campaign_id,))
        for r in recipients:
            cur.execute(
                """
                INSERT INTO campaign_recipients (
                    campaign_id, contact_id, rendered_message, is_custom_edited, is_approved, status
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    campaign_id,
                    r["contact_id"],
                    r["rendered_message"],
                    1 if r.get("is_custom_edited") else 0,
                    1 if r.get("is_approved", True) else 0,
                    r.get("status", "Pending"),
                ),
            )
        cur.execute(
            "UPDATE campaigns SET total_contacts = ? WHERE id = ?",
            (len(recipients), campaign_id),
        )
        conn.commit()
        conn.close()

    def get_campaigns(self, client_id: int) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        rows = conn.execute(
            """
            SELECT c.*, COALESCE(a.name, 'All') AS audience_name,
                   COALESCE(t.name, 'Custom') AS template_name
            FROM campaigns c
            LEFT JOIN audiences a ON c.audience_id = a.id
            LEFT JOIN templates t ON c.template_id = t.id
            WHERE c.client_id = ?
            ORDER BY c.id DESC
            """,
            (client_id,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_campaign(self, client_id: int, campaign_id: int) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        row = conn.execute(
            "SELECT * FROM campaigns WHERE id = ? AND client_id = ?",
            (campaign_id, client_id),
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def get_campaign_recipients(self, campaign_id: int) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        rows = conn.execute(
            """
            SELECT cr.*, ct.name AS contact_name, ct.business_name, ct.phone, ct.city, ct.category
            FROM campaign_recipients cr
            JOIN contacts ct ON cr.contact_id = ct.id
            WHERE cr.campaign_id = ?
            ORDER BY cr.id ASC
            """,
            (campaign_id,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def update_recipient_message(self, recipient_id: int, new_message: str, is_approved: bool = True) -> None:
        conn = self.get_connection()
        conn.execute(
            """
            UPDATE campaign_recipients
            SET rendered_message = ?, is_custom_edited = 1, is_approved = ?
            WHERE id = ?
            """,
            (new_message, 1 if is_approved else 0, recipient_id),
        )
        conn.commit()
        conn.close()

    def approve_campaign(self, client_id: int, campaign_id: int) -> None:
        conn = self.get_connection()
        conn.execute(
            """
            UPDATE campaigns
            SET status = 'Approved', approved_at = CURRENT_TIMESTAMP
            WHERE id = ? AND client_id = ?
            """,
            (campaign_id, client_id),
        )
        conn.commit()
        conn.close()

    def update_campaign_status(self, client_id: int, campaign_id: int, status: str) -> None:
        conn = self.get_connection()
        extra = ""
        if status == "Running":
            extra = ", started_at = COALESCE(started_at, CURRENT_TIMESTAMP)"
        elif status in ("Completed", "Cancelled"):
            extra = ", completed_at = CURRENT_TIMESTAMP"
        conn.execute(
            f"UPDATE campaigns SET status = ?{extra} WHERE id = ? AND client_id = ?",
            (status, campaign_id, client_id),
        )
        conn.commit()
        conn.close()

    def record_recipient_result(
        self,
        client_id: int,
        campaign_id: int,
        recipient_id: int,
        contact_id: int,
        message_body: str,
        status: str,
        error_message: str = "",
    ) -> None:
        conn = self.get_connection()
        cur = conn.cursor()
        sent_at = datetime.now().isoformat(timespec="seconds") if status == "Sent" else None
        cur.execute(
            """
            UPDATE campaign_recipients
            SET status = ?, error_message = ?, sent_at = COALESCE(?, sent_at)
            WHERE id = ?
            """,
            (status, error_message, sent_at, recipient_id),
        )

        # Mirror status onto the client's contact record
        contact_wa_status = "🟢 Replied" if status == "Replied" else (
            "Sent" if status == "Sent" else f"Failed: {error_message[:40]}" if status == "Failed" else status
        )
        cur.execute(
            "UPDATE contacts SET whatsapp_status = ? WHERE id = ? AND client_id = ?",
            (contact_wa_status, contact_id, client_id),
        )

        # Append to message history
        cur.execute(
            """
            INSERT INTO message_history (client_id, contact_id, campaign_id, channel, direction, message_body, status)
            VALUES (?, ?, ?, 'whatsapp', ?, ?, ?)
            """,
            (
                client_id,
                contact_id,
                campaign_id,
                "inbound_detected" if status == "Replied" else "outbound",
                message_body,
                status,
            ),
        )

        # Refresh campaign aggregate counts
        counts = cur.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'Sent' THEN 1 ELSE 0 END) AS s,
                SUM(CASE WHEN status = 'Replied' THEN 1 ELSE 0 END) AS r,
                SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END) AS f
            FROM campaign_recipients
            WHERE campaign_id = ?
            """,
            (campaign_id,),
        ).fetchone()
        cur.execute(
            """
            UPDATE campaigns
            SET sent_count = ?, replied_count = ?, failed_count = ?
            WHERE id = ? AND client_id = ?
            """,
            (counts["s"] or 0, counts["r"] or 0, counts["f"] or 0, campaign_id, client_id),
        )
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Message History
    # ------------------------------------------------------------------
    def get_message_history(self, client_id: int, contact_id: Optional[int] = None) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        if contact_id is not None:
            rows = conn.execute(
                """
                SELECT mh.*, c.name AS contact_name, c.phone
                FROM message_history mh
                JOIN contacts c ON mh.contact_id = c.id
                WHERE mh.client_id = ? AND mh.contact_id = ?
                ORDER BY mh.id DESC
                """,
                (client_id, contact_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT mh.*, c.name AS contact_name, c.phone
                FROM message_history mh
                JOIN contacts c ON mh.contact_id = c.id
                WHERE mh.client_id = ?
                ORDER BY mh.id DESC
                LIMIT 200
                """,
                (client_id,),
            ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Meetings
    # ------------------------------------------------------------------
    def create_meeting(
        self,
        client_id: int,
        title: str,
        scheduled_at: str,
        contact_id: Optional[int] = None,
        location_or_link: str = "",
        notes: str = "",
    ) -> int:
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO meetings (client_id, contact_id, title, scheduled_at, location_or_link, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (client_id, contact_id, title.strip(), scheduled_at.strip(), location_or_link.strip(), notes.strip()),
        )
        meeting_id = cur.lastrowid
        conn.commit()
        conn.close()
        return meeting_id

    def get_meetings(self, client_id: int) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        rows = conn.execute(
            """
            SELECT m.*, COALESCE(c.name, '') AS contact_name, COALESCE(c.phone, '') AS contact_phone
            FROM meetings m
            LEFT JOIN contacts c ON m.contact_id = c.id
            WHERE m.client_id = ?
            ORDER BY m.scheduled_at ASC
            """,
            (client_id,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def update_meeting_status(self, client_id: int, meeting_id: int, status: str) -> None:
        conn = self.get_connection()
        conn.execute(
            "UPDATE meetings SET status = ? WHERE id = ? AND client_id = ?",
            (status, meeting_id, client_id),
        )
        conn.commit()
        conn.close()

    def delete_meeting(self, client_id: int, meeting_id: int) -> None:
        conn = self.get_connection()
        conn.execute("DELETE FROM meetings WHERE id = ? AND client_id = ?", (meeting_id, client_id))
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Client Analytics
    # ------------------------------------------------------------------
    def get_client_analytics(self, client_id: int) -> Dict[str, Any]:
        conn = self.get_connection()
        total_contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE client_id = ?", (client_id,)
        ).fetchone()[0]
        sent_contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE client_id = ? AND LOWER(whatsapp_status) LIKE '%sent%'",
            (client_id,),
        ).fetchone()[0]
        replied_contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE client_id = ? AND LOWER(whatsapp_status) LIKE '%replied%'",
            (client_id,),
        ).fetchone()[0]
        pending_contacts = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE client_id = ? AND (whatsapp_status = 'Pending' OR whatsapp_status = '')",
            (client_id,),
        ).fetchone()[0]
        total_templates = conn.execute(
            "SELECT COUNT(*) FROM templates WHERE client_id = ?", (client_id,)
        ).fetchone()[0]
        total_campaigns = conn.execute(
            "SELECT COUNT(*) FROM campaigns WHERE client_id = ?", (client_id,)
        ).fetchone()[0]
        upcoming_meetings = conn.execute(
            "SELECT COUNT(*) FROM meetings WHERE client_id = ? AND status = 'Scheduled'",
            (client_id,),
        ).fetchone()[0]
        conn.close()

        reply_rate = round((replied_contacts / sent_contacts) * 100, 1) if sent_contacts > 0 else 0.0
        return {
            "total_contacts": total_contacts,
            "sent_contacts": sent_contacts,
            "replied_contacts": replied_contacts,
            "pending_contacts": pending_contacts,
            "total_templates": total_templates,
            "total_campaigns": total_campaigns,
            "upcoming_meetings": upcoming_meetings,
            "reply_rate": reply_rate,
        }
