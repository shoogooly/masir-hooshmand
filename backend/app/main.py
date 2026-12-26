from app.api.competition import router as competition_router
from app.api.external_results import router as external_results_router
from app.api.academic_calendars import router as academic_calendars_router
from app.api.plan_management import router as plan_management_router
from app.api.books import router as books_router
from app.api.site_information import router as site_information_router
from app.api.motivational_quotes import router as motivational_quotes_router
from app.api.onboarding_flow import router as onboarding_flow_router
from app.api.exam_files import router as exam_files_router
from app.api.passwords import router as passwords_router
from app.api.study_reports import router as study_reports_router
from app.api.ai import router as ai_router
from app.api.ai_planner import router as ai_planner_router
from app.api.advisor_evaluation import router as advisor_evaluation_router
from app.api.content import router as content_router
from app.api.bale import router as bale_router
from app.api.integrations import router as integrations_router
from app.account_deletion import purge_worker
from app.ai_jobs import worker as ai_worker, path_worker
from app.bale_service import polling_worker as bale_polling_worker
from threading import Event, Thread
from contextlib import asynccontextmanager
import logging
import time
from pathlib import Path
from uuid import uuid4
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.encoders import jsonable_encoder
from app.api.extended import router as extended_router
from app.api.school_exams import router as school_exams_router
from app.api.admin_students_ext import router as admin_students_router
from app.api.subscription_ext import router as subscription_router
from app.api.router import router
from app.api.accounts_ext import router as accounts_router
from app.core.config import settings
from app.core.security import csrf_guard
from app.db.session import Base, SessionLocal, engine
from app.services import seed_database


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger("masir-hooshmand")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.env != "production":
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)
        from app.api.motivational_quotes import install_quote_collection
        install_quote_collection(db)
    ai_stop = Event()
    ai_thread = Thread(target=ai_worker, args=(ai_stop,), daemon=True, name="weekly-ai")
    ai_thread.start()
    paths = Thread(target=path_worker, args=(ai_stop,), daemon=True, name="daily-study-path")
    paths.start()
    cleanup = Thread(target=purge_worker, args=(ai_stop,), daemon=True, name="account-cleanup")
    cleanup.start()
    bale_stop = Event()
    bale_thread = Thread(target=bale_polling_worker, args=(bale_stop,), daemon=True, name="bale-polling")
    bale_thread.start()
    from app.bale_daily_reports import worker as daily_report_worker
    daily_thread = Thread(target=daily_report_worker, args=(bale_stop,), daemon=True, name="bale-daily-reports")
    daily_thread.start()
    try:
        yield
    finally:
        ai_stop.set()
        bale_stop.set()
        cleanup.join(timeout=3)
        ai_thread.join(timeout=2)
        paths.join(timeout=2)
        bale_thread.join(timeout=3)
        daily_thread.join(timeout=3)


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error request_id=%s", request_id)
        raise
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, (time.perf_counter() - start) * 1000)
    return response


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": {
        "code": detail.get("code", f"HTTP_{exc.status_code}"),
        "message": detail.get("message", str(exc.detail)), "details": detail.get("details", []),
    }, "request_id": request.headers.get("X-Request-ID")}, headers={**(exc.headers or {}), "Cache-Control": "no-store"})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    details = jsonable_encoder(exc.errors(), custom_encoder={ValueError: str})
    return JSONResponse(status_code=422, content={"success": False, "error": {"code": "VALIDATION_ERROR", "message": "اطلاعات ورودی معتبر نیست", "details": details}, "request_id": request.headers.get("X-Request-ID")})


@app.get("/health")
def health():
    return {"status": "ok", "service": "masir-hooshmand-api", "version": "1.0.0"}


app.include_router(external_results_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(academic_calendars_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(plan_management_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(extended_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(school_exams_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(admin_students_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(subscription_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(accounts_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(exam_files_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(passwords_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(study_reports_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(books_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(competition_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(site_information_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(motivational_quotes_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(ai_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(ai_planner_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(advisor_evaluation_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(content_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])

app.include_router(onboarding_flow_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(bale_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])
app.include_router(integrations_router, prefix="/api/v1", dependencies=[Depends(csrf_guard)])


static_root = Path(settings.static_dir).resolve() if settings.static_dir else None
if static_root and (static_root / "index.html").is_file():
    @app.api_route("/downloads/{filename}", methods=["GET", "HEAD"], include_in_schema=False)
    def android_download(filename: str):
        folder = static_root / "downloads"
        package = (folder / filename).resolve()
        if package.parent != folder or package.suffix != ".apk" or not package.is_file():
            raise HTTPException(404, "فایل دانلود پیدا نشد")
        return FileResponse(package, media_type="application/vnd.android.package-archive", filename=package.name)

    @app.get("/{full_path:path}", include_in_schema=False)
    def frontend_app(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "یافت نشد")
        requested = (static_root / full_path).resolve()
        if requested.is_relative_to(static_root) and requested.is_file():
            cache_control = ("public, max-age=31536000, immutable"
                             if requested.parent == static_root / "assets" else
                             "no-cache, must-revalidate")
            return FileResponse(requested, headers={"Cache-Control": cache_control})
        # Missing hashed bundles are not SPA routes. Never serve HTML as JavaScript.
        if full_path.startswith("assets/"):
            raise HTTPException(404, "فایل پیدا نشد")
        return FileResponse(static_root / "index.html", headers={"Cache-Control": "no-cache, must-revalidate"})
