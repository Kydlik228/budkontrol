# Імпортує всі модулі з моделями, щоб вони зареєстрували таблиці в Base.metadata
from app.auth import models as _auth_models  # noqa: F401
from app.meta import models as _meta_models  # noqa: F401
from app.projects import models as _projects_models  # noqa: F401
from app.requests.attachments import models as _attachments_models  # noqa: F401
from app.requests.history import models as _history_models  # noqa: F401
from app.requests.payments import models as _payments_models  # noqa: F401
from app.requests.refunds import models as _refunds_models  # noqa: F401
from app.requests.reports import models as _reports_models  # noqa: F401
from app.requests.requests import models as _requests_models  # noqa: F401
from app.requests.work_items import models as _work_items_models  # noqa: F401
from app.users.credentials import models as _credentials_models  # noqa: F401
from app.users.two_factor import models as _two_factor_models  # noqa: F401
from app.users.user_states import models as _user_states_models  # noqa: F401
from app.users.users import models as _users_models  # noqa: F401
