"""Background QThread workers for scraping, WhatsApp sending, and optional AI variations."""

import threading
from typing import Optional
from PySide6.QtCore import QThread, Signal

from core import ai_service, scraper_service, whatsapp_service
from core.database import Database


class ScraperWorker(QThread):
    log_line = Signal(str)
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(
        self,
        db: Database,
        client_id: int,
        keyword: str,
        location: str,
        audience_id: Optional[int],
        max_leads: int,
        filter_mode: str,
        min_rating: float,
        min_reviews: int,
        headless: bool,
    ):
        super().__init__()
        self.db = db
        self.client_id = client_id
        self.keyword = keyword
        self.location = location
        self.audience_id = audience_id
        self.max_leads = max_leads
        self.filter_mode = filter_mode
        self.min_rating = min_rating
        self.min_reviews = min_reviews
        self.headless = headless

    def run(self) -> None:
        try:
            result = scraper_service.scrape_for_client(
                db=self.db,
                client_id=self.client_id,
                keyword=self.keyword,
                location=self.location,
                audience_id=self.audience_id,
                max_leads=self.max_leads,
                filter_mode=self.filter_mode,
                min_rating=self.min_rating,
                min_reviews=self.min_reviews,
                headless=self.headless,
                log_callback=self.log_line.emit,
            )
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class WhatsAppCampaignWorker(QThread):
    log_line = Signal(str)
    progress = Signal(int, int)
    qr_needed = Signal(str)
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(self, db: Database, client_id: int, campaign_id: int, check_replies: bool = False):
        super().__init__()
        self.db = db
        self.client_id = client_id
        self.campaign_id = campaign_id
        self.check_replies = check_replies
        self.stop_event = threading.Event()
        self._qr_event = threading.Event()
        self._qr_confirmed = False

    def respond_qr(self, confirmed: bool) -> None:
        self._qr_confirmed = confirmed
        self._qr_event.set()

    def stop(self) -> None:
        self.stop_event.set()
        self._qr_confirmed = False
        self._qr_event.set()

    def _wait_for_qr(self, message: str) -> bool:
        self._qr_event.clear()
        self._qr_confirmed = False
        self.qr_needed.emit(message)
        self._qr_event.wait()
        return self._qr_confirmed

    def run(self) -> None:
        try:
            result = whatsapp_service.run_client_campaign(
                db=self.db,
                client_id=self.client_id,
                campaign_id=self.campaign_id,
                on_log=self.log_line.emit,
                on_progress=self.progress.emit,
                wait_for_qr_confirmation=self._wait_for_qr,
                stop_event=self.stop_event,
                check_replies=self.check_replies,
            )
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class AIVariationWorker(QThread):
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        base_message: str,
        brand_name: str,
        business_category: str = "",
        audience_name: str = "",
        tone: str = "professional and warm",
    ):
        super().__init__()
        self.base_message = base_message
        self.brand_name = brand_name
        self.business_category = business_category
        self.audience_name = audience_name
        self.tone = tone

    def run(self) -> None:
        try:
            text = ai_service.generate_message_variation(
                base_message=self.base_message,
                brand_name=self.brand_name,
                business_category=self.business_category,
                audience_name=self.audience_name,
                tone=self.tone,
            )
            self.finished_ok.emit(text)
        except Exception as exc:
            self.failed.emit(str(exc))
