import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

for name, value in {
    "DATABASE_URL": "sqlite://",
    "DATABASE_HOSTNAME": "localhost",
    "DATABASE_PORT": "5432",
    "DATABASE_PASSWORD": "test",
    "DATABASE_NAME": "test",
    "DATABASE_USERNAME": "test",
    "SECRET_KEY": "test-only-secret",
    "ALGORITHM": "HS256",
    "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
}.items():
    os.environ[name] = value

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models, oauth2
from app.config import settings
from app.database import Base, get_db
from app.routers import submissions, test_case
from app.vercel_execution import SandboxExecutionError


class SubmissionWorkflowTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)

        self.app = FastAPI()
        self.app.include_router(submissions.router)
        self.app.include_router(test_case.router)
        self.app.dependency_overrides[get_db] = self._get_db

        with self.session_factory() as session:
            self.user = models.Users(
                first_name="Test",
                second_name="User",
                email="test@example.com",
                password="hashed",
            )
            session.add(self.user)
            session.commit()
            session.refresh(self.user)
            self.user_id = self.user.id

        self.app.dependency_overrides[oauth2.get_current_user] = (
            lambda: SimpleNamespace(id=self.user_id)
        )
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _get_db(self):
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def _problem(self):
        with self.session_factory() as session:
            problem = models.Problems(
                title="Addition",
                description="Read and add two integers.",
                difficulty="Easy",
                constraints="",
                input_format="",
                output_format="",
                time_limit=2,
                memory_limit=128000,
                execution_mode="stdin",
            )
            session.add(problem)
            session.commit()
            session.refresh(problem)
            return problem.id

    def _result(self, stdout="5\n", status_id=3):
        return {
            "status": {
                "id": status_id,
                "description": "Accepted",
            },
            "stdout": stdout,
            "stderr": None,
            "compile_output": None,
            "time": "0.01",
            "memory": 1024,
        }

    def test_run_returns_output_without_creating_a_submission(self):
        problem_id = self._problem()

        with patch(
            "app.routers.submissions.execute_cpp_batch",
            return_value=[self._result()],
        ) as execute:
            response = self.client.post(
                "/submissions/run",
                json={
                    "problem_id": problem_id,
                    "source_code": "#include <iostream>\nusing namespace std;\nint main(){int a,b;cin>>a>>b;cout<<a+b;}",
                    "language": "cpp",
                    "stdin": "2 3\n",
                    "expected_output": "5",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "Accepted")
        self.assertTrue(response.json()["passed"])

        self.assertEqual(
            execute.call_args.args[1],
            ["2 3\n"],
        )

        with self.session_factory() as session:
            self.assertEqual(
                session.query(models.Submission).count(),
                0,
            )

    def test_run_uses_local_whitespace_tolerant_comparison(self):
        problem_id = self._problem()

        with patch(
            "app.routers.submissions.execute_cpp_batch",
            return_value=[
                self._result(stdout=" 5 \r\n", status_id=3)
            ],
        ):
            response = self.client.post(
                "/submissions/run",
                json={
                    "problem_id": problem_id,
                    "source_code": "int main(){return 0;}",
                    "language": "cpp",
                    "stdin": "",
                    "expected_output": " 5\n",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "Accepted")
        self.assertTrue(response.json()["passed"])

    def test_submit_checks_visible_and_hidden_cases_and_saves_result(self):
        problem_id = self._problem()

        with self.session_factory() as session:
            session.add_all(
                [
                    models.TestCases(
                        problem_id=problem_id,
                        input_data="2 3\n",
                        expected_out="5\n",
                        is_hidden=False,
                    ),
                    models.TestCases(
                        problem_id=problem_id,
                        input_data="10 20\n",
                        expected_out="30\n",
                        is_hidden=True,
                    ),
                ]
            )
            session.commit()

        with patch(
            "app.routers.submissions.execute_cpp_batch",
            return_value=[
                self._result("5\n"),
                self._result("30\n"),
            ],
        ) as execute:
            response = self.client.post(
                "/submissions/",
                json={
                    "problem_id": problem_id,
                    "source_code": "#include <iostream>\nusing namespace std;\nint main(){int a,b;cin>>a>>b;cout<<a+b;}",
                    "language": "cpp",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "Accepted")
        self.assertEqual(response.json()["test_cases_passed"], 2)
        self.assertEqual(response.json()["test_cases_total"], 2)

        self.assertEqual(execute.call_count, 1)
        self.assertEqual(
            execute.call_args.args[1],
            ["2 3\n", "10 20\n"],
        )

        with self.session_factory() as session:
            saved = session.query(models.Submission).one()
            self.assertEqual(saved.user_id, self.user_id)
            self.assertEqual(saved.status, "Accepted")

    def test_onlinecompiler_submit_preserves_hidden_test_privacy(self):
        problem_id = self._problem()

        with self.session_factory() as session:
            session.add_all(
                [
                    models.TestCases(
                        problem_id=problem_id,
                        input_data="2 3\n",
                        expected_out="5\n",
                        is_hidden=False,
                    ),
                    models.TestCases(
                        problem_id=problem_id,
                        input_data="private input",
                        expected_out="private expected output",
                        is_hidden=True,
                    ),
                ]
            )
            session.commit()

        online_results = [
            {
                **self._result("5\n"),
                "hidden": False,
                "verdict": "accepted",
            },
            {
                "status": {"id": 3},
                "stdout": None,
                "stderr": None,
                "compile_output": "",
                "time": None,
                "memory": None,
                "verdict": "accepted",
                "hidden": True,
            },
        ]
        with (
            patch.object(settings, "execution_provider", "onlinecompiler"),
            patch(
                "app.routers.submissions.execute_onlinecompiler_batch",
                return_value=online_results,
            ) as execute,
        ):
            response = self.client.post(
                "/submissions/",
                json={
                    "problem_id": problem_id,
                    "source_code": "int main(){return 0;}",
                    "language": "cpp",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "Accepted")
        self.assertEqual(response.json()["test_cases_passed"], 2)
        self.assertNotIn("private input", response.text)
        self.assertNotIn("private expected output", response.text)
        self.assertEqual(
            execute.call_args.kwargs["hidden_flags"],
            [False, True],
        )
        self.assertEqual(
            execute.call_args.kwargs["expected_outputs"],
            ["5\n", "private expected output"],
        )

    def test_onlinecompiler_run_reports_wrong_answer_as_failed(self):
        problem_id = self._problem()
        result = {
            **self._result(stdout="29\n"),
            "status": {"id": 4},
            "hidden": False,
            "verdict": "wrong_answer",
        }

        with (
            patch.object(settings, "execution_provider", "onlinecompiler"),
            patch(
                "app.routers.submissions.execute_onlinecompiler_batch",
                return_value=[result],
            ),
        ):
            response = self.client.post(
                "/submissions/run",
                json={
                    "problem_id": problem_id,
                    "source_code": "int main(){return 0;}",
                    "language": "cpp",
                    "stdin": "10 20",
                    "expected_output": "30",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "Wrong Answer")
        self.assertFalse(response.json()["passed"])

    def test_hidden_cases_are_not_returned_by_public_test_case_endpoint(self):
        problem_id = self._problem()

        with self.session_factory() as session:
            session.add_all(
                [
                    models.TestCases(
                        problem_id=problem_id,
                        input_data="public",
                        expected_out="visible",
                        is_hidden=False,
                    ),
                    models.TestCases(
                        problem_id=problem_id,
                        input_data="secret",
                        expected_out="hidden",
                        is_hidden=True,
                    ),
                ]
            )
            session.commit()

        response = self.client.get(
            f"/problems/{problem_id}/testcases/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(
            response.json()[0]["input_data"],
            "public",
        )

    def test_submission_requires_authentication_and_valid_problem(self):
        self.app.dependency_overrides.pop(
            oauth2.get_current_user
        )

        unauthenticated = self.client.post(
            "/submissions/",
            json={
                "problem_id": 1,
                "source_code": "int main(){return 0;}",
                "language": "cpp",
            },
        )

        self.assertEqual(unauthenticated.status_code, 401)

        self.app.dependency_overrides[oauth2.get_current_user] = (
            lambda: SimpleNamespace(id=self.user_id)
        )

        missing_problem = self.client.post(
            "/submissions/",
            json={
                "problem_id": 9999,
                "source_code": "int main(){return 0;}",
                "language": "cpp",
            },
        )

        self.assertEqual(missing_problem.status_code, 404)

    def test_sandbox_unavailable_returns_gateway_error_without_submission(self):
        problem_id = self._problem()

        with patch(
            "app.routers.submissions.execute_cpp_batch",
            side_effect=SandboxExecutionError("service unavailable"),
        ):
            response = self.client.post(
                "/submissions/run",
                json={
                    "problem_id": problem_id,
                    "source_code": "int main(){return 0;}",
                    "language": "cpp",
                    "stdin": "",
                },
            )

        self.assertEqual(response.status_code, 502)

        with self.session_factory() as session:
            self.assertEqual(
                session.query(models.Submission).count(),
                0,
            )


if __name__ == "__main__":
    unittest.main()