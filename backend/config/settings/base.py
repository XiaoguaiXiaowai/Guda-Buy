"""公共配置：所有环境共享，环境相关差异放在 dev/prod/test。"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env.str("DJANGO_SECRET_KEY", default="insecure-dev-only-secret-key")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["127.0.0.1", "localhost"])

# ---------------------------------------------------------------------------
# 应用
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "django_filters",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "apps.common",
    "apps.console",
    "apps.accounts",
    "apps.catalog",
    "apps.cms",
    "apps.cart",
    "apps.orders",
    "apps.payments",
    "apps.coupons",
    "apps.notifications",
    "apps.reviews",
    "apps.support",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "apps.common.middleware.RequestIDMiddleware",
    "apps.common.middleware.AccessLogMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# 数据库（MariaDB，MySQL 兼容）
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": env.str("DB_NAME", default="guda_dev"),
        "USER": env.str("DB_USER", default="guda_app"),
        "PASSWORD": env.str("DB_PASSWORD", default=""),
        "HOST": env.str("DB_HOST", default="127.0.0.1"),
        "PORT": env.str("DB_PORT", default="3306"),
        "CONN_MAX_AGE": 60,
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
        "TEST": {"CHARSET": "utf8mb4", "COLLATION": "utf8mb4_unicode_ci"},
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# 缓存 / Redis（DB 划分见架构文档 3.6）
# ---------------------------------------------------------------------------
REDIS_URL = env.str("REDIS_URL", default="redis://127.0.0.1:6379/0")
REDIS_KEY_PREFIX = env.str("REDIS_KEY_PREFIX", default="guda:dev")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": REDIS_KEY_PREFIX,
        "TIMEOUT": 300,
    },
    # 验证码、限流、锁定计数等易失数据（Redis DB3，架构文档 3.6）
    "security": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env.str("REDIS_SECURITY_URL", default=f"{REDIS_URL.rsplit('/', 1)[0]}/3"),
        "KEY_PREFIX": REDIS_KEY_PREFIX,
        "TIMEOUT": 300,
    },
}

# ---------------------------------------------------------------------------
# Celery
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env.str("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/1")
CELERY_RESULT_BACKEND = env.str("CELERY_RESULT_BACKEND", default="redis://127.0.0.1:6379/2")
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = "Asia/Shanghai"
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_ALWAYS_EAGER = False
CELERY_BEAT_SCHEDULE = {
    "orders-cancel-timeout": {
        "task": "orders.tasks.cancel_timeout_orders",
        "schedule": 60.0,
    },
    "orders-auto-confirm": {
        "task": "orders.tasks.auto_confirm_orders",
        "schedule": 3600.0,
    },
    "coupons-expire": {
        "task": "coupons.tasks.expire_user_coupons",
        "schedule": 86400.0,
    },
    "coupons-expiring-remind": {
        "task": "coupons.tasks.remind_expiring_coupons",
        "schedule": 86400.0,
    },
    "support-close-inactive": {
        "task": "support.tasks.close_inactive_conversations",
        "schedule": 3600.0,
    },
    "console-archive-audit-logs": {
        "task": "console.tasks.archive_audit_logs",
        "schedule": 86400.0,
    },
    "console-cleanup-expired-exports": {
        "task": "console.tasks.cleanup_expired_exports",
        "schedule": 86400.0,
    },
}

# ---------------------------------------------------------------------------
# DRF / OpenAPI
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
        "rest_framework.filters.SearchFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "apps.common.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        # 仅对 /api/v1/admin/** 写方法生效，其余请求直接放行（T7.1）
        "apps.console.throttles.AdminWriteThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "600/min",
        "login": "5/min",
        "register": "3/min",
        "email_code": "3/min",
        "admin_write": "120/min",
        "admin_export": "10/hour",
    },
    "UNAUTHENTICATED_USER": None,
}

# 仅压测环境使用：置 1 时关闭限流，默认不生效
if env.bool("GUDA_DISABLE_THROTTLE", default=False):
    REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

SPECTACULAR_SETTINGS = {
    "TITLE": "GUDA 在线电商网站 API",
    "DESCRIPTION": "GUDA 商城开放接口（OpenAPI 3.0）",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
}

# ---------------------------------------------------------------------------
# 认证 / 密码 / JWT
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=30)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# refresh 走 HttpOnly Cookie（架构文档 3.7）
AUTH_REFRESH_COOKIE_NAME = "refresh"
AUTH_REFRESH_COOKIE_PATH = "/api/v1/auth/"
AUTH_REFRESH_COOKIE_SECURE = not DEBUG

# 账号安全参数
AUTH_LOGIN_MAX_FAILURES = 5
AUTH_LOGIN_LOCK_MINUTES = 15
AUTH_EMAIL_CODE_TTL_SECONDS = 300
AUTH_EMAIL_CODE_RESEND_SECONDS = 60
AUTH_EMAIL_CODE_MAX_FAILURES = 5
AUTH_EMAIL_CODE_DAILY_LIMIT = 10
AUTH_PASSWORD_RESET_TTL_SECONDS = 1800

# ---------------------------------------------------------------------------
# 国际化 / 静态资源
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# ---------------------------------------------------------------------------
# 日志（JSON 行，字段规范见架构文档 5.7）
# ---------------------------------------------------------------------------
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "apps.common.logging.JsonFormatter"},
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "filters": {"request_id": {"()": "apps.common.logging.RequestIDFilter"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["request_id"],
        },
        "app_file": {
            "class": "logging.handlers.WatchedFileHandler",
            "filename": LOG_DIR / "app.log",
            "encoding": "utf-8",
            "formatter": "json",
            "filters": ["request_id"],
        },
        "error_file": {
            "class": "logging.handlers.WatchedFileHandler",
            "filename": LOG_DIR / "error.log",
            "encoding": "utf-8",
            "formatter": "json",
            "filters": ["request_id"],
            "level": "ERROR",
        },
    },
    "root": {"handlers": ["console", "app_file", "error_file"], "level": "INFO"},
    "loggers": {
        "guda.access": {"handlers": ["app_file"], "level": "INFO", "propagate": False},
        "guda.admin": {"handlers": ["console", "app_file"], "level": "INFO", "propagate": False},
        "django.request": {
            "handlers": ["console", "error_file"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

# ---------------------------------------------------------------------------
# 业务参数
# ---------------------------------------------------------------------------
APP_ORDER_TIMEOUT_MINUTES = env.int("APP_ORDER_TIMEOUT_MINUTES", default=30)
APP_SITE_URL = env.str("APP_SITE_URL", default="http://localhost:5173")

# 商品中心（架构文档 10.2 / 3.6）
CATALOG_PRODUCT_CACHE_SECONDS = env.int("CATALOG_PRODUCT_CACHE_SECONDS", default=600)
CATALOG_CATEGORY_CACHE_SECONDS = env.int("CATALOG_CATEGORY_CACHE_SECONDS", default=3600)
CATALOG_LOW_STOCK_THRESHOLD = env.int("CATALOG_LOW_STOCK_THRESHOLD", default=5)
CATALOG_SUGGEST_LIMIT = env.int("CATALOG_SUGGEST_LIMIT", default=10)

# 购物车（架构文档 10.3）
CART_MAX_ITEMS = env.int("CART_MAX_ITEMS", default=50)
CART_ITEM_MAX_QUANTITY = env.int("CART_ITEM_MAX_QUANTITY", default=99)

# 订单（架构文档 10.4）
ORDER_FREE_SHIPPING_THRESHOLD = env.int("ORDER_FREE_SHIPPING_THRESHOLD", default=99)
ORDER_SHIPPING_AMOUNT = env.int("ORDER_SHIPPING_AMOUNT", default=10)
ORDER_AUTO_CONFIRM_DAYS = env.int("ORDER_AUTO_CONFIRM_DAYS", default=15)
ORDER_BATCH_LIMIT = env.int("ORDER_BATCH_LIMIT", default=100)
# 优惠券到期前提醒窗口（天）
COUPON_EXPIRING_DAYS = env.int("COUPON_EXPIRING_DAYS", default=3)

# 用户评价（架构文档 10.7）
REVIEW_WINDOW_DAYS = env.int("REVIEW_WINDOW_DAYS", default=7)
REVIEW_MAX_IMAGES = env.int("REVIEW_MAX_IMAGES", default=3)
REVIEW_IMAGE_MAX_BYTES = env.int("REVIEW_IMAGE_MAX_BYTES", default=5 * 1024 * 1024)
REVIEW_SENSITIVE_WORDS = env.list("REVIEW_SENSITIVE_WORDS", default=[])

# 在线客服（架构文档 10.11）
SUPPORT_AUTO_CLOSE_HOURS = env.int("SUPPORT_AUTO_CLOSE_HOURS", default=24)
SUPPORT_BATCH_LIMIT = env.int("SUPPORT_BATCH_LIMIT", default=100)

# 管理控制台（架构文档 12.2）
CONSOLE_DASHBOARD_CACHE_SECONDS = env.int("CONSOLE_DASHBOARD_CACHE_SECONDS", default=60)
CONSOLE_AUDIT_RETENTION_DAYS = env.int("CONSOLE_AUDIT_RETENTION_DAYS", default=365)
# 数据导出：同步阈值、单次上限、文件有效期与私有目录（架构文档 7.5 / 12.2）
CONSOLE_EXPORT_SYNC_LIMIT = env.int("CONSOLE_EXPORT_SYNC_LIMIT", default=2000)
CONSOLE_EXPORT_MAX_ROWS = env.int("CONSOLE_EXPORT_MAX_ROWS", default=100000)
CONSOLE_EXPORT_TTL_HOURS = env.int("CONSOLE_EXPORT_TTL_HOURS", default=24)
CONSOLE_PRIVATE_EXPORT_DIR = env.str("CONSOLE_PRIVATE_EXPORT_DIR", default="private/exports")
# 订单详情中按角色脱敏收货地址：命中角色只返回省市区与 ****，默认对客服脱敏
CONSOLE_ORDER_ADDRESS_MASKED_ROLES = env.list(
    "CONSOLE_ORDER_ADDRESS_MASKED_ROLES", default=["support"]
)

# CMS 内容运营（架构文档 10.9 / 3.6）
CMS_HOME_CACHE_SECONDS = env.int("CMS_HOME_CACHE_SECONDS", default=300)
CMS_PAGE_CACHE_SECONDS = env.int("CMS_PAGE_CACHE_SECONDS", default=1800)
CMS_HOME_RECOMMEND_LIMIT = env.int("CMS_HOME_RECOMMEND_LIMIT", default=8)
CMS_ALLOWED_IMAGE_HOSTS = env.list("CMS_ALLOWED_IMAGE_HOSTS", default=[])
CMS_CONTENT_MAX_LENGTH = env.int("CMS_CONTENT_MAX_LENGTH", default=20000)

PAYMENT_CALLBACK_SECRET = env.str("PAYMENT_CALLBACK_SECRET", default="")
FIELD_ENCRYPTION_KEY = env.str("FIELD_ENCRYPTION_KEY", default="")
JWT_ACCESS_MINUTES = env.int("JWT_ACCESS_MINUTES", default=30)
JWT_REFRESH_DAYS = env.int("JWT_REFRESH_DAYS", default=7)

EMAIL_HOST = env.str("MAIL_HOST", default="")
EMAIL_PORT = env.int("MAIL_PORT", default=587)
EMAIL_HOST_USER = env.str("MAIL_USER", default="")
EMAIL_HOST_PASSWORD = env.str("MAIL_PASSWORD", default="")
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = env.str("MAIL_USER", default="no-reply@guda.example.com")
