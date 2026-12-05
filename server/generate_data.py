
from schemas.user import StudentCreate, TeacherCreate, SuperTeacherCreate, ModeratorCreate
from services.users import UserService




async def create_test_users() -> None:

    users = [
        StudentCreate(
            role="STUDENT",
            full_name="Иван Студентов",
            group_name="ИВТ-101",
            grade_book="12345",
            email="stud@mail.ru",
            phone="+79000000001",
        ),
        TeacherCreate(
            role="TEACHER",
            full_name="Пётр Преподаватель",
            position="Доцент",
            email="teach@mail.ru",
            phone="+79000000002",
        ),
        SuperTeacherCreate(
            role="SUPER_TEACHER",
            full_name="Анна Декан",
            email="dean@mail.ru",
            phone="+79000000003",
        ),
        ModeratorCreate(
            role="MODERATOR",
            full_name="Михаил Админ",
            phone="+79000000004",
            email="mod@mail.ru"
        ),
    ]

    for data in users:
        try:
            user = await UserService.create_user(data)
            print(f"✅ {data.role:14s} | id={user.id} | {user.full_name}")
        except Exception as e:
            print(f"❌ {data.role:14s} | {data.full_name:20s} | {type(e).__name__}: {e}")
