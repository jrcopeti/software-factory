import json

from tests.harness import SOURCE, Env


class RouteTest(Env):
    def base_reviewers(self, risk="low"):
        """The routing keys of the harness repo's factory/config.json, with or without spec."""
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        return set(config["routing"][risk])

    def route_reviewers(self, risk="low", surfaces="none"):
        self.write_job()
        self.write_intake(risk=risk, surfaces=surfaces)
        res = self.route("001-add-dark-mode")
        self.assertEqual(res.returncode, 0, res.stderr)
        return set(self.job_state()["agents"]["reviewers"])

    def test_route_base_reviewers(self):
        self.assertEqual(self.route_reviewers(), self.base_reviewers())

    def test_harness_routes_like_the_template_whatever_this_repo_routes(self):
        template = json.loads((SOURCE / "templates" / "config.json").read_text())["routing"]
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        self.assertEqual(config["routing"], template)
        self.assertEqual(self.route_reviewers(), set(template["low"]))

    def test_route_ui_with_frontend_off(self):
        self.assertEqual(self.route_reviewers(surfaces="ui"), self.base_reviewers())

    def test_route_ui_with_frontend_on(self):
        self.set_config(frontend=True)
        self.assertEqual(self.route_reviewers(surfaces="ui"), self.base_reviewers() | {"ux", "ui"})

    def test_route_security_with_frontend_off_and_on(self):
        self.assertEqual(self.route_reviewers(surfaces="ui, security"), self.base_reviewers() | {"security"})
        self.set_config(frontend=True)
        self.assertEqual(self.route_reviewers(surfaces="security"), self.base_reviewers() | {"security"})

    def test_route_unknown_risk_is_refused(self):
        self.write_job()
        self.write_intake(risk="extreme")
        self.assertNotEqual(self.route("001-add-dark-mode").returncode, 0)
        self.assertIsNone(self.job_state()["agents"])

    def test_route_unknown_surface_is_refused(self):
        self.write_job()
        self.write_intake(surfaces="database")
        self.assertNotEqual(self.route("001-add-dark-mode").returncode, 0)
        self.assertIsNone(self.job_state()["agents"])

    def test_route_prints_the_agent_set(self):
        self.write_job()
        self.write_intake(surfaces="security")
        res = self.route("001-add-dark-mode")
        reviewers = self.job_state()["agents"]["reviewers"]
        self.assertEqual(list(reviewers)[-1], "security")
        self.assertEqual(res.stdout, "001-add-dark-mode: reviewers "
                         + ", ".join(f"{name} {model}" for name, model in reviewers.items()) + "\n")

    def test_route_rejected_intake_is_refused(self):
        self.write_job()
        self.write_intake(decision="REJECT")
        res = self.route("001-add-dark-mode")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("job: 001-add-dark-mode: route only an intake job that intake ACCEPTed", res.stderr)
        self.assertIsNone(self.job_state()["agents"])

    def test_route_without_intake_is_refused(self):
        self.write_job()
        res = self.route("001-add-dark-mode")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("job: 001-add-dark-mode has no intake.md", res.stderr)
        self.assertIsNone(self.job_state()["agents"])

    def test_agents_command_is_gone(self):
        self.write_job()
        self.write_intake()
        res = self.job("agents", "001-add-dark-mode", "{}")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("bad arguments: agents 001-add-dark-mode {}", res.stderr)
        self.assertIn("Usage:", res.stderr)
        self.assertIsNone(self.job_state()["agents"])
