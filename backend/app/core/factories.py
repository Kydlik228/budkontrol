from __future__ import annotations

from dataclasses import dataclass

from app.auth.attempts import AttemptLimiter
from app.auth.login_service import LoginService
from app.auth.repository import LoginAttemptRepository, WebAccessRepository
from app.auth.service import AuthService
from app.backups.service import BackupService
from app.core.database import Database
from app.editors.service import EditorService
from app.meta.repository import MetaRepository
from app.notifications.service import NotificationService
from app.office.service import OfficeService
from app.office.snapshot import SnapshotService
from app.projects.repository import ProjectRepository
from app.projects.service import ProjectService
from app.requests.attachments.repository import AttachmentRepository
from app.requests.attachments.service import AttachmentService
from app.requests.history.repository import HistoryRepository
from app.requests.operations.service import OperationService
from app.requests.payments.repository import PaymentRepository
from app.requests.payments.service import PaymentService
from app.requests.refunds.repository import RefundRepository
from app.requests.reports.repository import ReportRepository
from app.requests.reports.service import ReportService
from app.requests.requests.repository import RequestRepository
from app.requests.requests.service import RequestService
from app.requests.work_items.repository import WorkItemRepository
from app.training.service import TrainingService
from app.users.credentials.repository import CredentialsRepository
from app.users.credentials.service import CredentialsService
from app.users.two_factor.repository import TwoFactorRepository
from app.users.two_factor.service import TwoFactorService
from app.users.user_states.repository import UserStateRepository
from app.users.users.repository import UserRepository
from app.users.users.service import UserService


@dataclass(frozen=True)
class Services:
    """Усі сервіси однієї бази: робочої або навчальної."""
    db: Database
    meta: MetaRepository
    user_repo: UserRepository
    user_states: UserStateRepository
    auth: AuthService
    login: LoginService
    credentials: CredentialsService
    two_factor: TwoFactorService
    users: UserService
    projects: ProjectService
    requests: RequestService
    payments: PaymentService
    reports: ReportService
    attachments: AttachmentService
    operations: OperationService
    office: OfficeService
    editors: EditorService
    backups: BackupService
    training: TrainingService
    notifications: NotificationService


def build_services(db: Database) -> Services:
    # repositories
    meta_repo = MetaRepository(db)
    user_repo = UserRepository(db)
    state_repo = UserStateRepository(db)
    access_repo = WebAccessRepository(db)
    project_repo = ProjectRepository(db)
    work_item_repo = WorkItemRepository(db)
    payment_repo = PaymentRepository(db)
    report_repo = ReportRepository(db)
    refund_repo = RefundRepository(db)
    history_repo = HistoryRepository(db)
    request_repo = RequestRepository(
        db, work_item_repo, payment_repo, report_repo, refund_repo, AttachmentRepository(db), history_repo
    )

    # services
    notifications = NotificationService(db, meta_repo, user_repo, request_repo, history_repo)
    credentials = CredentialsService(CredentialsRepository(db))
    two_factor = TwoFactorService(db, TwoFactorRepository(db), user_repo)
    auth = AuthService(db, access_repo, user_repo, meta_repo, two_factor)
    login = LoginService(auth, credentials, two_factor, AttemptLimiter(LoginAttemptRepository(db)))
    users = UserService(
        db, user_repo, state_repo, access_repo, meta_repo, notifications, credentials, two_factor
    )
    projects = ProjectService(db, project_repo, meta_repo)
    requests = RequestService(db, request_repo, work_item_repo, history_repo, projects)
    attachments = AttachmentService(db, meta_repo, requests)
    snapshots = SnapshotService(meta_repo, user_repo, projects, requests)

    return Services(
        db=db,
        meta=meta_repo,
        user_repo=user_repo,
        user_states=state_repo,
        auth=auth,
        login=login,
        credentials=credentials,
        two_factor=two_factor,
        users=users,
        projects=projects,
        requests=requests,
        payments=PaymentService(db, payment_repo, history_repo, requests),
        reports=ReportService(db, report_repo, refund_repo, history_repo, requests),
        attachments=attachments,
        operations=OperationService(
            db, meta_repo, user_repo, request_repo, attachments, snapshots, notifications
        ),
        office=OfficeService(db, meta_repo, user_repo, users, snapshots),
        editors=EditorService(request_repo, project_repo),
        backups=BackupService(db, snapshots),
        training=TrainingService(db, request_repo),
        notifications=notifications,
    )
