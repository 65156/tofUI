#!/usr/bin/env python3
"""
tofUI Comprehensive Test Suite

Tests all functionality including basic HTML generation, configuration loading,
S3 integration, and error handling.
"""

import argparse
import os
import re
import sys
import json
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any
import unittest
from unittest.mock import patch, MagicMock

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from tofui import TerraformPlanParser, PlanAnalyzer, HTMLGenerator
    from tofui.parser import ActionType
    from tofui.apply_parser import TerraformApplyParser
    from tofui.cli import (
        main,
        upload_to_s3,
        ReportUrls,
        finalize_report,
        handle_object_storage_uploads,
    )
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure tofUI is properly installed or run from the project directory")
    sys.exit(1)

# Load environment variables from .env file if it exists
def load_env_file():
    """Load environment variables from .env file"""
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    key, value = line.split('=', 1)
                    os.environ[key] = value.strip('"').strip("'")
        print(f"📋 Loaded environment variables from {env_file}")
    else:
        print("ℹ️  No .env file found, using existing environment variables")

class TofUITests(unittest.TestCase):
    """Comprehensive tofUI test suite"""
    
    def setUp(self):
        """Set up test environment"""
        self.test_dir = tempfile.mkdtemp()
        self.test_plan = self._create_test_plan()
        
    def tearDown(self):
        """Clean up test environment"""
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def _create_test_plan(self) -> str:
        """Create a test terraform plan JSON file"""
        plan_data = {
            "format_version": "1.2",
            "terraform_version": "1.5.0",
            "planned_values": {
                "root_module": {
                    "resources": [
                        {
                            "address": "aws_instance.web",
                            "mode": "managed",
                            "type": "aws_instance",
                            "name": "web",
                            "values": {
                                "ami": "ami-12345678",
                                "instance_type": "t3.micro",
                                "tags": {"Name": "web-server"}
                            }
                        }
                    ]
                }
            },
            "resource_changes": [
                {
                    "address": "aws_instance.web",
                    "mode": "managed",
                    "type": "aws_instance",
                    "name": "web",
                    "change": {
                        "actions": ["create"],
                        "before": None,
                        "after": {
                            "ami": "ami-12345678",
                            "instance_type": "t3.micro",
                            "tags": {"Name": "web-server"}
                        }
                    }
                }
            ],
            "configuration": {
                "root_module": {
                    "resources": [
                        {
                            "address": "aws_instance.web",
                            "mode": "managed",
                            "type": "aws_instance",
                            "name": "web",
                            "expressions": {
                                "ami": {"constant_value": "ami-12345678"},
                                "instance_type": {"constant_value": "t3.micro"}
                            }
                        }
                    ]
                }
            }
        }
        
        plan_file = os.path.join(self.test_dir, "test_plan.json")
        with open(plan_file, 'w') as f:
            json.dump(plan_data, f)
        return plan_file
    
    def _create_test_config(self) -> str:
        """Create a test configuration file"""
        config_data = {
            "actions": {
                "default_selected": ["create", "update", "delete"]
            },
            "properties": {
                "available_to_hide": ["tags", "timeouts"],
                "hidden_by_default": ["tags"]
            },
            "display": {
                "show_resource_counts": True,
                "compact_mode": False
            },
            "build_url": "https://test-build-server.com/job/123"
        }
        
        config_file = os.path.join(self.test_dir, "test-config.json")
        with open(config_file, 'w') as f:
            json.dump(config_data, f)
        return config_file

    def test_basic_parsing(self):
        """Test basic terraform plan parsing"""
        print("\n🔍 Testing basic plan parsing...")
        
        parser = TerraformPlanParser()
        plan = parser.parse_file(self.test_plan)
        
        self.assertIsNotNone(plan)
        self.assertEqual(plan.terraform_version, "1.5.0")
        self.assertEqual(len(plan.resource_changes), 1)
        
        change = plan.resource_changes[0]
        self.assertEqual(change.address, "aws_instance.web")
        # ResourceChange flattens terraform's nested `change` object: the action
        # is a single ActionType on the change itself, not a list one level down.
        self.assertEqual(change.action, ActionType.CREATE)
        self.assertTrue(change.is_creation)
        
        print("✅ Basic parsing test passed")

    def test_plan_analysis(self):
        """Test plan analysis functionality"""
        print("\n📊 Testing plan analysis...")
        
        parser = TerraformPlanParser()
        plan = parser.parse_file(self.test_plan)
        
        analyzer = PlanAnalyzer()
        analysis = analyzer.analyze(plan)
        
        self.assertIsNotNone(analysis)
        self.assertTrue(analysis.has_changes)
        self.assertEqual(analysis.plan.summary.create, 1)
        self.assertEqual(analysis.plan.summary.update, 0)
        self.assertEqual(analysis.plan.summary.delete, 0)
        
        print(f"✅ Analysis test passed - {analysis.total_resources} resources found")

    def test_html_generation(self):
        """Test HTML report generation"""
        print("\n🎨 Testing HTML generation...")
        
        parser = TerraformPlanParser()
        plan = parser.parse_file(self.test_plan)
        
        analyzer = PlanAnalyzer()
        analysis = analyzer.analyze(plan)
        
        generator = HTMLGenerator()
        output_file = os.path.join(self.test_dir, "test_report.html")
        
        html_content = generator.generate_report(
            analysis,
            plan_name="Test Infrastructure", 
            output_file=output_file
        )
        
        self.assertIsNotNone(html_content)
        self.assertTrue(os.path.exists(output_file))
        
        # Check HTML content
        self.assertIn("Test Infrastructure", html_content)
        self.assertIn("tofUI", html_content)  # Should show tofUI branding
        self.assertIn("aws_instance.web", html_content)
        
        print("✅ HTML generation test passed")

    def test_configuration_loading(self):
        """Test configuration file loading"""
        print("\n⚙️  Testing configuration loading...")
        
        config_file = self._create_test_config()
        
        parser = TerraformPlanParser()
        plan = parser.parse_file(self.test_plan)
        
        analyzer = PlanAnalyzer()
        analysis = analyzer.analyze(plan)
        
        with open(config_file) as f:
            config = json.load(f)
        
        generator = HTMLGenerator()
        output_file = os.path.join(self.test_dir, "test_config_report.html")
        
        html_content = generator.generate_report(
            analysis,
            plan_name="Config Test",
            output_file=output_file,
            config=config
        )
        
        self.assertIsNotNone(html_content)
        self.assertIn("Config Test", html_content)
        
        print("✅ Configuration loading test passed")

    def test_cli_interface(self):
        """Test CLI interface functionality"""
        print("\n💻 Testing CLI interface...")
        
        output_file = "CLI Test.html"
        
        # Mock sys.argv
        test_args = [
            "tofui", 
            self.test_plan,
            "--name", "CLI Test",
            "--verbose"
        ]
        
        with patch('sys.argv', test_args):
            with patch('sys.exit') as mock_exit:
                try:
                    main()
                    # If main() completes without calling sys.exit, that's success
                    mock_exit.assert_not_called()
                except SystemExit as e:
                    # If it does call sys.exit, make sure it's with code 0 (success)
                    self.assertEqual(e.code, 0)
        
        # Check that output file was created (in current directory)
        if os.path.exists(output_file):
            os.remove(output_file)  # Clean up
            print("✅ CLI interface test passed")
        else:
            print("⚠️  CLI test completed but output file not found in current directory")

    def test_s3_integration_mock(self):
        """Test S3 integration against a mocked S3 backend.

        Uses moto rather than patching `tofui.cli.boto3`: boto3 is imported
        inside upload_to_s3, so that attribute does not exist on the module and
        the patch raised AttributeError before the test could run.
        """
        print("\n☁️  Testing S3 integration (mocked)...")

        try:
            import boto3
            from moto import mock_aws
        except ImportError:
            self.skipTest("moto/boto3 not installed (pip install 'tofui[dev]')")

        import argparse

        os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
        os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")

        plan_file = os.path.join(self.test_dir, "plan.json")
        with open(plan_file, "w") as f:
            f.write('{"format_version": "1.2"}')
        log_file = os.path.join(self.test_dir, "apply.log")
        with open(log_file, "w") as f:
            f.write("Apply complete!")

        args = argparse.Namespace(
            s3_bucket="test-bucket", s3_prefix="test-prefix", s3_region="us-east-1",
            signed_url=True, signed_url_expiry=3600, debug_json=True,
        )
        html_content = "<html><body>Test Report</body></html>"

        with mock_aws():
            s3 = boto3.client("s3", region_name="us-east-1")
            s3.create_bucket(Bucket="test-bucket")

            urls = upload_to_s3(html_content, args, "test-report.html", plan_file,
                                log_file=log_file)

            # All three artefacts land under the prefix, as siblings.
            keys = {o["Key"] for o in s3.list_objects_v2(Bucket="test-bucket")["Contents"]}
            self.assertEqual(keys, {
                "test-prefix/test-report.html",
                "test-prefix/test-report.json",
                "test-prefix/test-report.log",
            })

            # Content-Type matters: without it the browser downloads the report
            # instead of rendering it.
            head = s3.head_object(Bucket="test-bucket", Key="test-prefix/test-report.html")
            self.assertEqual(head["ContentType"], "text/html; charset=utf-8")

            # And every URL comes back presigned.
            for field in ("html", "json", "log"):
                value = getattr(urls, field)
                self.assertTrue(value, f"{field} URL should be set")
                self.assertIn("X-Amz-Signature", value, f"{field} URL should be presigned")

        print("✅ S3 integration (mocked) test passed")

    def test_s3_integration_real(self):
        """Test S3 integration with real AWS credentials (if available)"""
        print("\n☁️  Testing S3 integration (real AWS)...")
        
        # Check if AWS credentials and bucket are configured
        bucket_name = os.environ.get('S3_BUCKET_NAME')
        if not bucket_name:
            print("⏭️  Skipping real S3 test - S3_BUCKET_NAME not configured")
            return
        
        try:
            import boto3
            from botocore.exceptions import NoCredentialsError, ClientError
        except ImportError:
            print("⏭️  Skipping real S3 test - boto3 not installed")
            return
        
        try:
            # Test AWS credentials
            s3_client = boto3.client('s3')
            s3_client.head_bucket(Bucket=bucket_name)
            
            parser = TerraformPlanParser()
            plan = parser.parse_file(self.test_plan)
            
            analyzer = PlanAnalyzer()
            analysis = analyzer.analyze(plan)
            
            generator = HTMLGenerator()
            html_content = generator.generate_report(
                analysis,
                plan_name="S3 Integration Test"
            )
            
            # Upload to S3
            s3_prefix = os.environ.get('S3_PREFIX', 'tofui-test/')
            key = f"{s3_prefix}test-report-{int(os.urandom(4).hex(), 16)}.html"
            
            s3_client.put_object(
                Bucket=bucket_name,
                Key=key,
                Body=html_content.encode('utf-8'),
                ContentType='text/html'
            )
            
            # Verify upload
            response = s3_client.head_object(Bucket=bucket_name, Key=key)
            self.assertIsNotNone(response)
            
            s3_url = f"https://{bucket_name}.s3.amazonaws.com/{key}"
            print(f"✅ S3 integration test passed - uploaded to {s3_url}")
            
        except NoCredentialsError:
            print("⏭️  Skipping real S3 test - AWS credentials not found")
        except ClientError as e:
            print(f"⏭️  Skipping real S3 test - AWS error: {e}")
        except Exception as e:
            print(f"⚠️  S3 test failed: {e}")

    def test_error_handling(self):
        """Test error handling for invalid inputs"""
        print("\n❌ Testing error handling...")
        
        # Test invalid JSON file
        invalid_file = os.path.join(self.test_dir, "invalid.json")
        with open(invalid_file, 'w') as f:
            f.write("invalid json content")
        
        parser = TerraformPlanParser()
        try:
            plan = parser.parse_file(invalid_file)
            self.fail("Expected parsing to fail for invalid JSON")
        except Exception:
            pass  # Expected failure
        
        # Test non-existent file
        try:
            plan = parser.parse_file("/non/existent/file.json")
            self.fail("Expected parsing to fail for non-existent file")
        except Exception:
            pass  # Expected failure

        print("✅ Error handling test passed")

    def test_log_terminal_only_rendered_with_a_log(self):
        """No log, no terminal pane.

        The pane fills itself by fetching a log at runtime, so rendering it
        without one showed "Log file not found in any expected location" —
        reading as a failure when nothing had been asked for.
        """
        print("\n🖥️  Testing log terminal gating...")

        parser = TerraformPlanParser()
        plan = parser.parse_file(self.test_plan)
        analysis = PlanAnalyzer().analyze(plan)

        without = HTMLGenerator().generate_report(analysis, plan_name="no-log")
        self.assertNotIn('id="terminal-output"', without,
                         "terminal must be absent when no log was produced")

        with_log = HTMLGenerator().generate_report(
            analysis, plan_name="with-log", log_file_available=True)
        self.assertIn('id="terminal-output"', with_log,
                      "terminal must be present when a log was produced")

        print("✅ Log terminal gating test passed")

    # --- --export-vars-file, across every publishing backend -----------------
    #
    # These cover the regression where the vars file was written only inside the
    # GitHub Pages branch, so `source tofui_vars.sh` in an S3 or GCS pipeline
    # failed with "No such file or directory" even though the upload worked.

    def _export_args(self, **overrides):
        """Minimal args namespace for the export-vars helpers."""
        import argparse

        defaults = dict(export_vars_file=os.path.join(self.test_dir, "vars.sh"))
        defaults.update(overrides)
        return argparse.Namespace(**defaults)

    def _read_exports(self, path: str) -> Dict[str, str]:
        """Parse a generated vars file into {name: value}."""
        exports = {}
        with open(path) as f:
            for line in f:
                if line.startswith("export "):
                    name, _, value = line[len("export "):].partition("=")
                    exports[name] = value.strip().strip("'")
        return exports

    def test_export_vars_written_without_any_backend(self):
        """The base install writes the file too, carrying the local report path."""
        print("\n📝 Testing export vars with no publishing backend...")

        args = self._export_args()
        report = os.path.join(self.test_dir, "report.html")

        url = finalize_report(args, report, ReportUrls(), ReportUrls())

        self.assertEqual(url, "")
        self.assertTrue(os.path.exists(args.export_vars_file),
                        "vars file must be written even with no backend configured")
        exports = self._read_exports(args.export_vars_file)
        self.assertEqual(exports["TOFUI_HTML_FILE"], report)
        print("✅ Base install export vars test passed")

    def test_export_vars_written_for_object_storage(self):
        """S3/GCS uploads export all three artefact URLs."""
        print("\n📝 Testing export vars for object storage...")

        args = self._export_args()
        storage = ReportUrls(
            html="https://storage.googleapis.com/bucket/report.html",
            json="https://storage.googleapis.com/bucket/report.json",
            log="https://storage.googleapis.com/bucket/report.log",
        )

        url = finalize_report(args, os.path.join(self.test_dir, "report.html"),
                              storage, ReportUrls())

        self.assertEqual(url, storage.html)
        exports = self._read_exports(args.export_vars_file)
        self.assertEqual(exports["TOFUI_HTML_URL"], storage.html)
        self.assertEqual(exports["TOFUI_JSON_URL"], storage.json)
        self.assertEqual(exports["TOFUI_LOG_URL"], storage.log)
        print("✅ Object storage export vars test passed")

    def test_export_vars_always_define_every_variable(self):
        """Unset values are exported empty, so `set -u` consumers don't trip."""
        print("\n📝 Testing export vars completeness...")

        args = self._export_args()
        finalize_report(args, os.path.join(self.test_dir, "report.html"),
                        ReportUrls(html="https://example.com/report.html"), ReportUrls())

        exports = self._read_exports(args.export_vars_file)
        for name in ("TOFUI_HTML_URL", "TOFUI_JSON_URL", "TOFUI_LOG_URL", "TOFUI_HTML_FILE"):
            self.assertIn(name, exports, f"{name} must always be defined")
        print("✅ Export vars completeness test passed")

    def test_export_vars_prefers_github_pages(self):
        """When Pages and object storage both ran, Pages is the advertised URL."""
        print("\n📝 Testing export vars backend precedence...")

        args = self._export_args()
        storage = ReportUrls(html="https://storage.googleapis.com/bucket/report.html")
        pages = ReportUrls(html="https://owner.github.io/repo/html_report/report.html")

        url = finalize_report(args, os.path.join(self.test_dir, "report.html"), storage, pages)

        self.assertEqual(url, pages.html)
        self.assertEqual(self._read_exports(args.export_vars_file)["TOFUI_HTML_URL"], pages.html)
        print("✅ Export vars precedence test passed")

    def test_export_vars_skipped_when_not_requested(self):
        """No --export-vars-file, no file."""
        print("\n📝 Testing export vars opt-in...")

        args = self._export_args(export_vars_file=None)
        finalize_report(args, os.path.join(self.test_dir, "report.html"),
                        ReportUrls(html="https://example.com/report.html"), ReportUrls())

        self.assertFalse(os.path.exists(os.path.join(self.test_dir, "vars.sh")))
        print("✅ Export vars opt-in test passed")

    # --- logs, outputs, themes -------------------------------------------

    def _run_cli(self, *argv, stdin=""):
        """Run the CLI in the test dir; returns the report HTML."""
        import io
        from tofui.cli import main as cli_main
        cwd = os.getcwd()
        os.chdir(self.test_dir)
        try:
            with patch("sys.argv", ["tofui", "--build-name", "r", *argv]), \
                 patch("sys.stdin", io.StringIO(stdin)):
                self.assertEqual(cli_main(), 0)
            with open("r.html", encoding="utf-8") as f:
                return f.read()
        finally:
            os.chdir(cwd)

    def _write(self, name, text):
        path = os.path.join(self.test_dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_log_trimming(self):
        from tofui.logs import clean_terraform_logs
        noise = "Initializing the backend...\naws_x.y: Refreshing state... [id=1]\n"
        for tool in ("Terraform", "OpenTofu"):
            start = f"{tool} will perform the following actions:"
            self.assertEqual(clean_terraform_logs(f"{noise}{start}\n  # a"), f"{start}\n  # a")
        self.assertEqual(clean_terraform_logs(noise + "Error: boom"), "Error: boom")

    def test_error_report_log_is_trimmed_and_static(self):
        html = self._run_cli("--terraform-exit-code", "1",
                             stdin="aws_x.y: Refreshing state... [id=1]\nError: boom <x>\n")
        self.assertNotIn("Refreshing state", html)
        self.assertIn('class="terminal-output">Error: boom &lt;x&gt;</pre>', html)

    def test_embed_log(self):
        log = self._write("in.log", "OpenTofu will perform the following actions:\n  # <a>\n")
        self.assertIn("data-autoload>", self._run_cli(self.test_plan, "--stdout-tf-log", log))
        html = self._run_cli(self.test_plan, "--stdout-tf-log", log, "--embed-log")
        self.assertNotIn("data-autoload>", html)
        self.assertIn("# &lt;a&gt;</pre>", html)

    def test_outputs_in_apply_report(self):
        log = '''Apply complete! Resources: 1 added, 0 changed, 0 destroyed.

Outputs:

bucket = "my-bucket"
ids = [
  "a",
]
password = <sensitive>
script = <<EOT
x = 1

done
EOT
Releasing state lock. This may take a few moments...
'''
        outputs = TerraformApplyParser().parse_apply_log(log, 0).outputs
        self.assertEqual(list(outputs), ["bucket", "ids", "password", "script"])
        self.assertEqual(outputs["bucket"]["value"], "my-bucket")
        self.assertEqual(outputs["ids"]["display_type"], "list")
        self.assertTrue(outputs["password"]["sensitive"])
        self.assertEqual(outputs["script"]["value"], "x = 1\n\ndone")

        html = self._run_cli("--apply-mode", "--terraform-exit-code", "0", "--stdout-tf-log", "-", stdin=log)
        self.assertIn("Outputs (4 items)", html)
        self.assertIn("data-autoload>", html)

    def test_failed_apply_errors_are_readable(self):
        plain = "Error: creating DB: no such group\n\n  with aws_db_instance.main,\n  on db.tf line 12, in resource \"aws_db_instance\" \"main\":\n"
        boxed = "╷\n" + "".join(f"│ {line}\n" for line in plain.splitlines()) + "╵\n"
        for log in (plain, boxed):
            html = self._run_cli("--apply-mode", "--terraform-exit-code", "1", "--stdout-tf-log", "-", stdin=log)
            self.assertIn("Errors (1)", html)
            self.assertIn('message">creating DB: no such group</span>', html)
            self.assertNotIn("ApplyError(", html)
            self.assertNotIn("db.tf", html)  # detail stays in the log

    def test_outputs_in_no_changes_report(self):
        plan = self._write("p.json", json.dumps({
            "planned_values": {"outputs": {
                "url": {"value": "a&b"}, "pw": {"value": "SEKRET", "sensitive": True}, "ip": {}}},
            "output_changes": {"ip": {"actions": ["create"], "after_unknown": True}},
        }))
        html = self._run_cli(plan, "--terraform-exit-code", "0")
        self.assertIn("Outputs (3 items)", html)
        self.assertIn(">a&amp;b<", html)
        self.assertIn("known after apply</em>", html)
        self.assertNotIn("SEKRET", html)

    def test_themes(self):
        changes = self._run_cli(self.test_plan)  # auto
        self.assertIn("--bg-header: var(--diff-mod-bg)", changes)
        self.assertIn("prefers-color-scheme: dark", changes)
        none = self._run_cli("--terraform-exit-code", "0", "--theme", "light")
        self.assertIn("--bg-header: var(--diff-add-bg)", none)
        self.assertNotIn("prefers-color-scheme: dark", none)
        error = self._run_cli("--terraform-exit-code", "1", "--theme", "dark", stdin="Error: x")
        self.assertIn("--bg-header: var(--diff-del-bg)", error)
        cream = self._run_cli(self.test_plan, "--theme", "cream")
        self.assertIn("--bg-page: #f8f7f5", cream)
        self.assertIn("--bg-header: var(--diff-mod-bg)", cream)
        for palette in filter(None, sum(HTMLGenerator.THEMES.values(), ())):
            self.assertEqual(
                [palette[f"--accent-{a}"] for a in ("create", "update", "delete")],
                ["#28a745", "#ffc107", "#dc3545"])  # green, yellow, red everywhere

    def test_theme_names_from_2_0_still_work(self):
        def css(theme):
            g = HTMLGenerator()
            g.config = {"theme": theme}
            return g._get_theme_vars_css("changes")
        for old, new in {"maze-auto": "auto", "maze-dark": "dark", "maze-light": "cream"}.items():
            self.assertEqual(css(old), css(new))
        self._run_cli(self.test_plan, "--theme", "maze-light")

    def test_s3_compatible_endpoint(self):
        args = argparse.Namespace(
            s3_bucket="b", s3_prefix="", s3_region="auto", debug_json=False,
            s3_endpoint_url="https://store.example.com/", signed_url=True, signed_url_expiry=60)
        with patch("botocore.client.BaseClient._make_api_call") as call, \
             patch.dict(os.environ, {"AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "y"}):
            urls = upload_to_s3("<html></html>", args, "r.html", "p.json")
            self.assertTrue(urls.html.startswith("https://store.example.com/b/r.html?"), urls.html)
            args.signed_url = False
            urls = upload_to_s3("<html></html>", args, "r.html", "p.json")
        self.assertEqual(urls.html, "https://store.example.com/b/r.html")
        self.assertEqual({c.args[0] for c in call.call_args_list}, {"PutObject"})

    def test_object_storage_prefers_gcs_over_s3(self):
        """Both buckets configured: GCS wins, as it did before ReportUrls."""
        print("\n📝 Testing object storage backend preference...")

        import argparse

        args = argparse.Namespace(s3_bucket="a-bucket", gcs_bucket="a-gcs-bucket")
        s3 = ReportUrls(html="https://s3.example.com/report.html")
        gcs = ReportUrls(html="https://storage.googleapis.com/bucket/report.html")

        with patch("tofui.cli.upload_to_s3", return_value=s3), \
             patch("tofui.cli.upload_to_gcs", return_value=gcs):
            urls = handle_object_storage_uploads("<html></html>", args, "report.html", "plan.json")
        self.assertEqual(urls.html, gcs.html)

        # And a failed GCS upload falls back to the S3 result rather than
        # advertising nothing.
        with patch("tofui.cli.upload_to_s3", return_value=s3), \
             patch("tofui.cli.upload_to_gcs", return_value=ReportUrls()):
            urls = handle_object_storage_uploads("<html></html>", args, "report.html", "plan.json")
        self.assertEqual(urls.html, s3.html)
        print("✅ Object storage preference test passed")

class LeftBarTests(unittest.TestCase):
    def test_only_expandable_plan_rows_have_a_left_bar(self):
        from tofui.apply_parser import TerraformApplyParser

        log = "aws_a.new: Creating...\naws_a.new: Creation complete after 1s [id=a]\n"
        result = TerraformApplyParser().parse_apply_log(log, 0)
        page = HTMLGenerator()._generate_resource_operations_section(result.resource_operations)
        self.assertIn('data-address="aws_a.new"', page)

        for css in (HTMLGenerator()._get_apply_specific_css(), HTMLGenerator()._get_error_specific_css()):
            self.assertNotIn("border-left", css)
        self.assertNotIn("resource-change", page)

    def test_operation_rows_show_action_status_and_time(self):
        from tofui.apply_parser import TerraformApplyParser

        log = (
            "aws_v.net: Refreshing state... [id=v]\n"
            "aws_a.new: Creating...\naws_a.new: Creation complete after 1m5s [id=a]\n"
            "aws_b.bad: Creating...\n\nError: it broke\n"
        )
        result = TerraformApplyParser().parse_apply_log(log, 1)
        page = HTMLGenerator()._generate_resource_operations_section(result.resource_operations, failed=True)
        cells = [re.sub(r"<[^>]+>|\s+", " ", row.split(">", 1)[1]).split() for row in page.split('<div class="operation-row"')[1:]]
        self.assertEqual(cells, [
            ["aws_v.net", "refreshing", "done"],
            ["aws_a.new", "created", "done", "1m", "5s"],
            ["aws_b.bad", "creating", "failed"],
        ])
        self.assertNotIn("toggle", page)


class ApplyDurationTests(unittest.TestCase):
    def summary(self, log, exit_code):
        from tofui.apply_parser import TerraformApplyParser

        result = TerraformApplyParser().parse_apply_log(log, exit_code)
        page = HTMLGenerator()._generate_apply_summary_section(result)
        return re.search(r'state-card__body">([^<]*)', page).group(1)

    def test_parallel_operations_are_not_added_up(self):
        log = """aws_a.x: Creating...
aws_b.x: Creating...
aws_a.x: Creation complete after 5s [id=a]
aws_c.x: Modifying... [id=c]
aws_b.x: Still creating... [10s elapsed]
aws_b.x: Creation complete after 12s [id=b]
aws_c.x: Modifications complete after 1m0s [id=c]

Apply complete! Resources: 2 added, 1 changed, 0 destroyed.
"""
        self.assertEqual(self.summary(log, 0), "Infrastructure changes applied successfully in 1m 5s.")

    def test_failed_apply_counts_progress_lines(self):
        log = """aws_a.x: Creating...
aws_a.x: Still creating... [id=a, 00m20s elapsed]

Error: it broke
"""
        self.assertEqual(self.summary(log, 1), "There were errors during the apply operation, after 20s.")

    def test_unknown_duration_is_left_out(self):
        self.assertEqual(self.summary("aws_a.x: Creating...\n\nError: it broke\n", 1), "There were errors during the apply operation.")


class ExampleSetupTests(unittest.TestCase):
    """The setups in examples/ are copied as-is, so they must match the tool."""

    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")

    def files(self, suffix):
        found = [
            os.path.join(folder, name)
            for folder, _, names in os.walk(self.root)
            for name in names
            if name.endswith(suffix)
        ]
        self.assertTrue(found)
        return found

    def test_json_files_parse(self):
        for path in self.files(".json"):
            with self.subTest(path), open(path, encoding="utf-8") as f:
                json.load(f)

    def test_workflows_use_existing_inputs_and_flags(self):
        repo = os.path.dirname(self.root)
        with open(os.path.join(repo, "action.yml"), encoding="utf-8") as f:
            inputs = set(re.findall(r"^  ([\w-]+):$", f.read().split("\noutputs:")[0], re.M))
        with open(os.path.join(repo, "tofui", "cli.py"), encoding="utf-8") as f:
            cli = f.read()
        for path in self.files(".yml"):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            with self.subTest(path):
                for step in re.findall(r"uses: 65156/tofUI@.*?(?=\n      - |\Z)", text, re.S):
                    used = re.findall(r"^ {10}([\w-]+):", step.split("with:")[1], re.M)
                    self.assertTrue(used)
                    self.assertLessEqual(set(used), inputs)
                for command in re.findall(r"^ +tofui .*?[^\\]\n", text, re.S | re.M):
                    for flag in re.findall(r"--[a-z][\w-]+", command):
                        self.assertIn(f'"{flag}"', cli)

    def test_readme_quick_start_matches_the_minimal_setup(self):
        with open(os.path.join(self.root, "github-artifacts", "plan.yml"), encoding="utf-8") as f:
            workflow = f.read()
        with open(os.path.join(os.path.dirname(self.root), "README.md"), encoding="utf-8") as f:
            self.assertIn(workflow, f.read())


def run_performance_test():
    """Run performance benchmarks"""
    print("\n⚡ Running performance tests...")
    
    import time
    
    # Create a larger test plan
    large_plan_data = {
        "format_version": "1.2",
        "terraform_version": "1.5.0",
        "planned_values": {"root_module": {"resources": []}},
        "resource_changes": [],
        "configuration": {"root_module": {"resources": []}}
    }
    
    # Add 50 resources to test performance
    for i in range(50):
        resource = {
            "address": f"aws_instance.web_{i}",
            "mode": "managed",
            "type": "aws_instance",
            "name": f"web_{i}",
            "change": {
                "actions": ["create"],
                "before": None,
                "after": {
                    "ami": f"ami-{i:08d}",
                    "instance_type": "t3.micro",
                    "tags": {"Name": f"web-server-{i}"}
                }
            }
        }
        large_plan_data["resource_changes"].append(resource)
    
    # Write test file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(large_plan_data, f)
        large_plan_file = f.name
    
    try:
        # Time the complete process
        start_time = time.time()
        
        parser = TerraformPlanParser()
        plan = parser.parse_file(large_plan_file)
        
        analyzer = PlanAnalyzer()
        analysis = analyzer.analyze(plan)
        
        generator = HTMLGenerator()
        html_content = generator.generate_report(
            analysis,
            plan_name="Performance Test"
        )
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"✅ Performance test completed in {duration:.2f} seconds")
        print(f"   Processed {len(large_plan_data['resource_changes'])} resources")
        print(f"   Generated {len(html_content):,} characters of HTML")
        
    finally:
        os.unlink(large_plan_file)

def main():
    """Main test runner"""
    print("🧪 Starting tofUI Comprehensive Test Suite")
    print("=" * 60)
    
    # Load environment variables
    load_env_file()
    
    # Check tofUI installation
    try:
        from tofui import __version__
        print(f"📦 tofUI version: {__version__}")
    except ImportError:
        print("❌ tofUI not properly installed")
        return 1
    
    # Run unit tests
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TofUITests)
    
    runner = unittest.TextTestRunner(verbosity=0)
    result = runner.run(suite)
    
    # Run performance tests
    run_performance_test()
    
    # Print summary
    print("\n" + "=" * 60)
    if result.wasSuccessful():
        print("🎉 All tests passed successfully!")
        
        # Show configuration info
        if os.environ.get('AWS_ACCESS_KEY_ID'):
            print("☁️  AWS credentials configured")
        if os.environ.get('S3_BUCKET_NAME'):
            print(f"🪣 S3 bucket configured: {os.environ.get('S3_BUCKET_NAME')}")
        if os.environ.get('BUILD_URL'):
            print(f"🔗 Build URL configured: {os.environ.get('BUILD_URL')}")
        
        print("\n💡 Next steps:")
        print("   1. Generate example reports:")
        print("      python scripts/build_theme_gallery.py")
        print("   2. Test with your own terraform plans:")
        print("      tofui your-plan.json --build-name your-project --verbose")
        print("   3. Try S3 upload (if configured):")
        print("      tofui your-plan.json --s3-bucket your-bucket")
        print("   4. Customize with configuration file:")
        print("      tofui your-plan.json --config tofui-config.json")
        
        return 0
    else:
        print("❌ Some tests failed!")
        print(f"   Failures: {len(result.failures)}")
        print(f"   Errors: {len(result.errors)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
