"""Render/lint the chart and publish real JUnit results for Rexo."""
import importlib.util
import tempfile
import subprocess
import sys
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

CHART = "charts/activitywatch"


def helm(*args):
    return subprocess.run(["helm", *args], text=True, capture_output=True)


class ChartTests(unittest.TestCase):
    def render(self, *args):
        r = helm("template", "test", CHART, *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_lint(self):
        r = helm("lint", CHART, "--strict")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_defaults(self):
        text = self.render()
        for expected in ("kind: StatefulSet", "replicas: 1", "name: aw-sync",
                         "name: syncthing", "kind: NetworkPolicy", "aw-sync sync",
                         "127.0.0.1:8384", "kind: PersistentVolumeClaim"):
            self.assertIn(expected, text)
        self.assertNotIn("kind: Ingress", text)
        self.assertNotIn("type: LoadBalancer", text)

    def test_oci_artifact_names(self):
        chart = helm("show", "chart", CHART)
        self.assertEqual(chart.returncode, 0, chart.stderr)
        self.assertIn("name: helm\n", chart.stdout)
        text = self.render()
        self.assertIn("ghcr.io/agile-north/activitywatch/server:", text)
        self.assertIn("name: test-activitywatch\n", text)

    def test_gui_ingress(self):
        text = self.render("--set", "syncthing.ingress.enabled=true,"
                           "syncthing.ingress.host=sync.example.org,"
                           "syncthing.ingress.tlsSecretName=sync-tls,"
                           "syncthing.gui.existingSecret=sync-login,"
                           "networkPolicy.guiPeers[0].namespaceSelector.matchLabels.role=ingress")
        for expected in ("host: \"sync.example.org\"", "sync-tls", "sync-login",
                         "0.0.0.0:8384", "name: test-activitywatch-gui",
                         "port: 8384", "name: syncthing-bootstrap"):
            self.assertIn(expected, text)

    def test_gui_ingress_missing_credentials(self):
        r = helm("template", "test", CHART, "--set", "syncthing.ingress.enabled=true")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("existingSecret", r.stderr)

    def test_gui_ingress_missing_peers(self):
        r = helm("template", "test", CHART, "--set",
                 "syncthing.ingress.enabled=true,syncthing.gui.existingSecret=login")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("guiPeers", r.stderr)

    def test_bootstrap_idempotency(self):
        spec = importlib.util.spec_from_file_location(
            "bootstrap", Path(CHART) / "files/configure_syncthing.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.xml"
            config.write_text('<configuration><device id="existing-peer"/>'
                              '<gui><user>admin</user><password>hash</password></gui>'
                              '</configuration>')
            module.configure(config, True)
            saved = config.read_bytes()
            module.configure(config, True)
            self.assertEqual(saved, config.read_bytes())
            root = ET.parse(config).getroot()
            self.assertEqual(root.find("folder").get("path"), "/sync")
            self.assertEqual(root.find("folder").get("id"), "activitywatch")
            self.assertEqual(root.find("device").get("id"), "existing-peer")
            self.assertEqual(root.find("gui/authMode").text, "static")

    def test_optional_components(self):
        text = self.render("--set", "sync.enabled=false,syncthing.enabled=false")
        self.assertNotIn("name: aw-sync", text)
        self.assertNotIn("name: syncthing", text)
        self.assertEqual(text.count("kind: PersistentVolumeClaim"), 1)

    def test_unauthenticated_ingress_rejected(self):
        r = helm("template", "test", CHART, "--set", "ingress.enabled=true")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("authenticated reverse proxy", r.stderr)

    def test_authenticated_ingress(self):
        text = self.render("--set", "ingress.enabled=true,ingress.authConfigured=true,"
                           "ingress.host=aw.example.org,ingress.tlsSecretName=aw-tls")
        self.assertIn("kind: Ingress", text)
        self.assertIn("aw-tls", text)

    def test_external_claims_and_image_override(self):
        text = self.render("--set", "persistence.data.existingClaim=existing-data,image.tag=custom")
        self.assertIn("claimName: existing-data", text)
        self.assertIn("/server:custom", text)
        self.assertEqual(text.count("kind: PersistentVolumeClaim"), 2)


class JUnitResult(unittest.TextTestResult):
    def __init__(self, *args):
        super().__init__(*args)
        self.cases = []

    def startTest(self, test):
        super().startTest(test)
        self.started = time.monotonic()
        self.case = ET.Element("testcase", classname=test.__class__.__name__,
                               name=test._testMethodName)
        self.cases.append(self.case)

    def stopTest(self, test):
        self.case.set("time", f"{time.monotonic() - self.started:.3f}")
        super().stopTest(test)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        ET.SubElement(self.case, "failure").text = self.failures[-1][1]

    def addError(self, test, err):
        super().addError(test, err)
        ET.SubElement(self.case, "error").text = self.errors[-1][1]


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    result = unittest.TextTestRunner(resultclass=JUnitResult, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ChartTests))
    suite = ET.Element("testsuite", name="activitywatch-chart",
                       tests=str(result.testsRun), failures=str(len(result.failures)),
                       errors=str(len(result.errors)))
    suite.extend(result.cases)
    ET.ElementTree(suite).write(output / "chart.xml", encoding="utf-8", xml_declaration=True)
    sys.exit(not result.wasSuccessful())
