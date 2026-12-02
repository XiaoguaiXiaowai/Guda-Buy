"""E2E 测试环境：沿用 dev，验证码邮件落盘，并放宽限流以支撑自动化链路。"""

from .dev import *  # noqa: F403

EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = BASE_DIR / "logs" / "e2e-mail"  # noqa: F405

REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        **REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],  # noqa: F405
        "anon": "6000/min",
        "user": "6000/min",
        "login": "600/min",
        "register": "600/min",
        "email_code": "600/min",
        # 视图级限流不受 GUDA_DISABLE_THROTTLE 影响，E2E 需放宽导出配额
        "admin_export": "1000/hour",
        "admin_write": "6000/min",
    },
}
