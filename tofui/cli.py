#!/usr/bin/env python3
"""
tofUI CLI

Command-line interface for generating beautiful terraform plan reports.
"""

import argparse
import sys
import os
from pathlib import Path
from typing import NamedTuple, Optional

from . import __version__
from .parser import TerraformPlanParser
from .analyzer import PlanAnalyzer
from .generator import HTMLGenerator
from .apply_parser import TerraformApplyParser
from .logs import clean_terraform_logs


class ReportUrls(NamedTuple):
    """Where one report ended up, per artefact.

    Every publishing backend returns this, so the URLs can be exported the same
    way no matter which one ran. An empty string means "not published" — the
    JSON is skipped unless --debug-json, and the log only exists in apply mode.
    """

    html: str = ""
    json: str = ""
    log: str = ""

    def __bool__(self) -> bool:
        # A backend that produced no report URL is falsey, so callers can keep
        # picking a winner with a plain `or`.
        return bool(self.html)


def sanitize_build_name(name: str) -> str:
    """Sanitize build name for URL and file system safety"""
    import re
    # Replace ALL non-alphanumeric chars (except hyphens/dots) with hyphens
    sanitized = re.sub(r'[^a-zA-Z0-9\-.]', '-', name)
    # Collapse multiple hyphens
    sanitized = re.sub(r'-+', '-', sanitized)
    # Remove leading/trailing hyphens
    return sanitized.strip('-').lower()


def read_terraform_errors_from_stdin():
    """Read terraform error output from stdin"""
    import sys
    
    # Check if stdin is connected to a pipe/file (not a terminal)
    if not sys.stdin.isatty():
        try:
            return sys.stdin.read()
        except:
            return None
    return None


def process_terraform_logs(log_source, output_log_file):
    """Process terraform logs from file or stdin and save to output file"""
    import sys
    import os
    
    log_content = None
    
    # Create logs directory if it doesn't exist
    log_dir = os.path.dirname(output_log_file)
    if log_dir and not os.path.exists(log_dir):
        try:
            os.makedirs(log_dir, exist_ok=True)
            print(f"📁 Created log directory: {log_dir}")
        except Exception as e:
            print(f"Warning: Failed to create log directory: {e}", file=sys.stderr)
    
    if log_source == '-':
        # Read from stdin
        if not sys.stdin.isatty():
            try:
                log_content = sys.stdin.read()
                print(f"📝 Read terraform logs from stdin")
            except Exception as e:
                print(f"Warning: Failed to read logs from stdin: {e}", file=sys.stderr)
                return False
        else:
            print("Warning: No stdin data available for logs", file=sys.stderr)
            return False
    else:
        # Read from file
        try:
            with open(log_source, 'r', encoding='utf-8', errors='replace') as f:
                log_content = f.read()
                print(f"📝 Read terraform logs from: {log_source}")
        except Exception as e:
            print(f"Warning: Failed to read log file '{log_source}': {e}", file=sys.stderr)
            return False
    
    return save_terraform_logs(log_content, output_log_file)


def save_terraform_logs(log_content, output_log_file):
    """Clean a terraform log and write it next to the report"""
    if not log_content:
        return False
    try:
        with open(output_log_file, 'w', encoding='utf-8') as f:
            f.write(clean_terraform_logs(log_content))
        print(f"💾 Terraform logs saved to: {output_log_file}")
        return True
    except Exception as e:
        print(f"Warning: Failed to process/save logs: {e}", file=sys.stderr)
        return False


def embed_log(args, config, log_file, available):
    """Put the saved log into the report config when a single-file report is wanted."""
    if available and (getattr(args, 'embed_log', False) or config.get('embed_log')):
        with open(log_file, 'r', encoding='utf-8') as f:
            config['log_text'] = f.read()


def handle_no_changes_scenario(args):
    """Handle terraform no-changes scenarios and generate no-changes reports"""
    print("✅ Handling Terraform No Changes Scenario...")
    
    # Sanitize build name
    original_build_name = args.build_name
    sanitized_build_name = sanitize_build_name(args.build_name)
    
    if sanitized_build_name != original_build_name:
        print(f"🔧 Sanitized build name: '{original_build_name}' → '{sanitized_build_name}'")
    
    # Load configuration if provided
    config = {}
    if args.config:
        if not os.path.exists(args.config):
            print(f"Error: Config file '{args.config}' not found.", file=sys.stderr)
            return 1
        try:
            import json
            with open(args.config, 'r') as f:
                config = json.load(f)
            print(f"📋 Loaded configuration from: {args.config}")
        except Exception as e:
            print(f"Error: Failed to load config file: {e}", file=sys.stderr)
            return 1
    
    # Add build_url from CLI if provided
    if args.build_url:
        config['build_url'] = args.build_url
    # --theme CLI flag overrides config file
    if getattr(args, 'theme', None):
        config['theme'] = args.theme

    display_name = args.display_name or original_build_name
    file_name = sanitized_build_name
    output_file = f"{file_name}.html"
    
    # Process terraform logs if provided
    log_file_available = False
    if args.stdout_tf_log:
        log_output_file = f"{file_name}.log"
        log_file_available = process_terraform_logs(args.stdout_tf_log, log_output_file)
        embed_log(args, config, log_output_file, log_file_available)
    
    print("🎨 Generating no-changes report...")
    
    # Create a minimal analysis for no-changes scenario
    from .parser import TerraformPlan, PlanSummary
    from .analyzer import PlanAnalysis
    from .generator import HTMLGenerator
    
    # Create a minimal plan object for no-changes
    plan_summary = PlanSummary(
        create=0,
        update=0, 
        delete=0,
        resources_total=0
    )
    
    # A plan with no resource changes still has outputs worth showing
    plan_data = {}
    if args.plan_file and os.path.exists(args.plan_file):
        try:
            import json
            with open(args.plan_file, 'r', encoding='utf-8') as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                plan_data = loaded
        except (OSError, ValueError) as e:
            print(f"Warning: Could not read outputs from '{args.plan_file}': {e}", file=sys.stderr)

    minimal_plan = TerraformPlan(
        terraform_version="99.99",  # fake default version for evaluation
        format_version="1.0",
        planned_values={},
        resource_changes=[],
        configuration=plan_data.get("configuration") or {},
        summary=plan_summary,
        outputs=TerraformPlanParser.extract_outputs(plan_data)
    )
    
    # Create minimal analysis
    analysis = PlanAnalysis(
        plan=minimal_plan,
        resource_groups=[],
        action_counts={},
        all_property_names=set()
    )
    
    generator = HTMLGenerator()
    html_content = generator.generate_report(
        analysis,
        plan_name=display_name,
        output_file=output_file,
        config=config,
        log_file_available=log_file_available
    )
    
    # Write the HTML file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ No-changes report generated: {output_file}")
    print(f"🌐 Open in browser: file://{os.path.abspath(output_file)}")
    
    # Handle uploads if requested
    storage_urls = handle_object_storage_uploads(
        html_content, args, output_file, args.plan_file or "terraform-no-changes.json",
        log_file=log_output_file if log_file_available else None,
        rebuild_html=lambda log_url: generator.generate_report(
            analysis,
            plan_name=display_name,
            output_file=None,  # keep the local copy relative/portable
            config={**config, 'log_url': log_url},
            log_file_available=log_file_available,
        ),
    )

    pages_urls = ReportUrls()
    if args.github_repo:
        pages_urls = upload_to_github_pages(html_content, args, output_file, args.plan_file or "terraform-no-changes.json", display_name)

    html_url = finalize_report(args, output_file, storage_urls, pages_urls)

    # Handle dashboard publishing if dashboard-repo is specified
    if getattr(args, 'dashboard_repo', None):
        publish_to_dashboard_wrapper(args, sanitized_build_name, display_name, html_url)
    
    return 0


def handle_terraform_apply_mode(args):
    """Handle terraform apply mode and generate apply reports"""
    print("🔧 Handling Terraform Apply Mode...")
    
    # Validate required parameters for apply mode
    if not args.stdout_tf_log:
        print("❌ Error: --stdout-tf-log is required for apply mode", file=sys.stderr)
        return 1
    
    # Validate terraform exit code
    terraform_exit_code = getattr(args, 'terraform_exit_code', None)
    if terraform_exit_code is None:
        print("❌ Error: --terraform-exit-code is required for apply mode", file=sys.stderr)
        return 1
    
    # Read apply log content
    apply_log_content = None
    if args.stdout_tf_log == '-':
        # Read from stdin
        if not sys.stdin.isatty():
            try:
                apply_log_content = sys.stdin.read()
                print("📝 Read terraform apply logs from stdin")
            except Exception as e:
                print(f"❌ Error reading apply logs from stdin: {e}", file=sys.stderr)
                return 1
        else:
            print("❌ Error: No stdin data available for apply logs", file=sys.stderr)
            return 1
    else:
        # Read from file
        try:
            with open(args.stdout_tf_log, 'r', encoding='utf-8', errors='replace') as f:
                apply_log_content = f.read()
                print(f"📝 Read terraform apply logs from: {args.stdout_tf_log}")
        except Exception as e:
            print(f"❌ Error reading apply log file '{args.stdout_tf_log}': {e}", file=sys.stderr)
            return 1
    
    if not apply_log_content:
        print("❌ Error: No apply log content available", file=sys.stderr)
        return 1
    
    # Parse the apply logs
    print("🔍 Parsing terraform apply logs...")
    apply_parser = TerraformApplyParser()
    apply_result = apply_parser.parse_apply_log(apply_log_content, terraform_exit_code)
    
    # Sanitize build name
    original_build_name = args.build_name
    sanitized_build_name = sanitize_build_name(args.build_name)
    
    if sanitized_build_name != original_build_name:
        print(f"🔧 Sanitized build name: '{original_build_name}' → '{sanitized_build_name}'")
    
    # Load configuration if provided
    config = {}
    if args.config:
        if not os.path.exists(args.config):
            print(f"❌ Error: Config file '{args.config}' not found.", file=sys.stderr)
            return 1
        try:
            import json
            with open(args.config, 'r') as f:
                config = json.load(f)
            print(f"📋 Loaded configuration from: {args.config}")
        except Exception as e:
            print(f"❌ Error: Failed to load config file: {e}", file=sys.stderr)
            return 1
    
    # Add build_url from CLI if provided
    if args.build_url:
        config['build_url'] = args.build_url
    # --theme CLI flag overrides config file
    if getattr(args, 'theme', None):
        config['theme'] = args.theme

    display_name = args.display_name or original_build_name
    file_name = sanitized_build_name
    output_file = f"{file_name}.html"
    
    # Process terraform logs for report display
    log_file_available = False
    if apply_log_content:
        log_output_file = f"{file_name}.log"
        log_file_available = save_terraform_logs(apply_log_content, log_output_file)
        embed_log(args, config, log_output_file, log_file_available)
    
    print("🎨 Generating apply report...")
    
    # Generate HTML report
    from .generator import HTMLGenerator
    generator = HTMLGenerator()
    html_content = generator.generate_apply_report(
        apply_result=apply_result,
        plan_name=display_name,
        output_file=output_file,
        config=config,
        log_file_available=log_file_available
    )
    
    # Write the HTML file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    # Print summary
    print_apply_summary(apply_result, output_file, args)
    
    print(f"✅ Apply report generated: {output_file}")
    print(f"🌐 Open in browser: file://{os.path.abspath(output_file)}")
    
    # Handle uploads if requested
    storage_urls = handle_object_storage_uploads(
        html_content, args, output_file, "terraform-apply.log",
        log_file=log_output_file if log_file_available else None,
        rebuild_html=lambda log_url: generator.generate_apply_report(
            apply_result=apply_result,
            plan_name=display_name,
            output_file=None,  # keep the local copy relative/portable
            config={**config, 'log_url': log_url},
            log_file_available=log_file_available,
        ),
    )

    pages_urls = ReportUrls()
    if args.github_repo:
        pages_urls = upload_to_github_pages(html_content, args, output_file, "terraform-apply.log", display_name)

    html_url = finalize_report(args, output_file, storage_urls, pages_urls)

    # Handle dashboard publishing if dashboard-repo is specified
    if getattr(args, 'dashboard_repo', None):
        publish_to_dashboard_wrapper(args, sanitized_build_name, display_name, html_url)
    
    return 0


def handle_terraform_error(args):
    """Handle terraform error scenarios and generate error reports"""
    print("🚨 Handling Terraform Error Scenario...")
    
    # Try to read error output from stdin
    error_output = read_terraform_errors_from_stdin()
    
    # If no stdin, try to read from the plan file if it exists (may contain error info)
    plan_error_data = None
    if args.plan_file and os.path.exists(args.plan_file):
        try:
            with open(args.plan_file, 'r') as f:
                plan_error_data = f.read()
                print(f"📄 Found plan file with potential error data: {args.plan_file}")
        except:
            plan_error_data = None
    
    # Sanitize build name
    original_build_name = args.build_name
    sanitized_build_name = sanitize_build_name(args.build_name)
    
    if sanitized_build_name != original_build_name:
        print(f"🔧 Sanitized build name: '{original_build_name}' → '{sanitized_build_name}'")
    
    # Load configuration if provided
    config = {}
    if args.config:
        if not os.path.exists(args.config):
            print(f"Error: Config file '{args.config}' not found.", file=sys.stderr)
            return 1
        try:
            import json
            with open(args.config, 'r') as f:
                config = json.load(f)
            print(f"📋 Loaded configuration from: {args.config}")
        except Exception as e:
            print(f"Error: Failed to load config file: {e}", file=sys.stderr)
            return 1
    
    # Add build_url from CLI if provided
    if args.build_url:
        config['build_url'] = args.build_url
    # --theme CLI flag overrides config file
    if getattr(args, 'theme', None):
        config['theme'] = args.theme

    display_name = args.display_name or original_build_name
    file_name = sanitized_build_name
    output_file = f"{file_name}.html"
    
    # Process terraform logs if provided
    log_file_available = False
    if args.stdout_tf_log:
        log_output_file = f"{file_name}.log"
        log_file_available = process_terraform_logs(args.stdout_tf_log, log_output_file)
        embed_log(args, config, log_output_file, log_file_available)
    
    print("🎨 Generating error report...")
    
    # Import generator and create error report
    from .generator import HTMLGenerator
    
    generator = HTMLGenerator()
    html_content = generator.generate_error_report(
        error_output=error_output,
        plan_error_data=plan_error_data,
        plan_name=display_name,
        output_file=output_file,
        config=config,
        log_file_available=log_file_available
    )
    
    # Write the HTML file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ Error report generated: {output_file}")
    print(f"🌐 Open in browser: file://{os.path.abspath(output_file)}")
    
    # Handle uploads if requested
    storage_urls = handle_object_storage_uploads(
        html_content, args, output_file, args.plan_file or "terraform-error.log",
        log_file=log_output_file if log_file_available else None,
        rebuild_html=lambda log_url: generator.generate_error_report(
            error_output=error_output,
            plan_error_data=plan_error_data,
            plan_name=display_name,
            output_file=None,  # keep the local copy relative/portable
            config={**config, 'log_url': log_url},
            log_file_available=log_file_available,
        ),
    )

    pages_urls = ReportUrls()
    if args.github_repo:
        pages_urls = upload_to_github_pages(html_content, args, output_file, args.plan_file or "terraform-error.log", display_name)

    html_url = finalize_report(args, output_file, storage_urls, pages_urls)

    # Handle dashboard publishing if dashboard-repo is specified
    if getattr(args, 'dashboard_repo', None):
        publish_to_dashboard_wrapper(args, sanitized_build_name, display_name, html_url)
    
    return 0


def parse_statuses(status_args):
    """
    Parse status arguments in format: type:code
    Example: terraform_plan:2 tfsec:0 codebuild:0
    """
    if not status_args:
        return {}
    
    statuses = {}
    for status_arg in status_args:
        if ':' not in status_arg:
            print(f"⚠️  Warning: Invalid status format '{status_arg}'. Expected format: type:code", file=sys.stderr)
            continue
        
        status_type, status_code = status_arg.split(':', 1)
        try:
            statuses[status_type] = int(status_code)
        except ValueError:
            print(f"⚠️  Warning: Invalid status code '{status_code}' for type '{status_type}'. Must be an integer.", file=sys.stderr)
            continue
    
    return statuses


def publish_to_dashboard_wrapper(args, sanitized_build_name, display_name, html_url):
    """Wrapper function to publish report to dashboard"""
    if not require_extra("requests", "dashboard", "Dashboard publishing"):
        return False

    from .publisher import publish_to_dashboard

    print("📊 Publishing to dashboard...")
    
    # Validate required parameters
    if not args.dashboard_repo:
        print("❌ Error: --dashboard-repo is required for dashboard publishing", file=sys.stderr)
        return False
    
    if not args.github_repo:
        print("❌ Error: --github-repo is required for dashboard publishing", file=sys.stderr)
        return False
    
    # Parse statuses
    statuses = parse_statuses(getattr(args, 'status', None))
    if not statuses:
        print("⚠️  Warning: No status indicators provided. Use --status to add status tracking.", file=sys.stderr)
    
    # Construct HTML URL if not provided
    if not html_url and args.github_repo:
        if args.github_enterprise_url:
            pages_url = f"{args.github_enterprise_url.replace('https://', 'https://pages.')}/{args.github_repo}"
        else:
            owner, repo = args.github_repo.split('/', 1)
            pages_url = f"https://{owner}.github.io/{repo}"
        
        if args.folder:
            html_url = f"{pages_url}/{args.folder}/html_report/{sanitized_build_name}.html"
        else:
            html_url = f"{pages_url}/html_report/{sanitized_build_name}.html"
    
    # Determine report type based on --apply-mode flag
    # --apply-mode indicates a build/deploy report, otherwise it's a test report
    report_type = 'build' if getattr(args, 'apply_mode', False) else 'test'
    
    print(f"📋 Dashboard: {args.dashboard_repo}")
    print(f"📦 Source: {args.github_repo}")
    print(f"📁 Folder: {getattr(args, 'folder', 'root')}")
    print(f"🏷️  Type: {report_type}")
    print(f"🔗 URL: {html_url or 'N/A'}")
    
    # Publish to dashboard
    try:
        success = publish_to_dashboard(
            dashboard_repo=args.dashboard_repo,
            source_repo=args.github_repo,
            folder=getattr(args, 'folder', None),
            report_type=report_type,
            build_name=args.build_name,
            html_url=html_url or '',
            statuses=statuses,
            github_token=getattr(args, 'github_token', None),
            github_enterprise_url=getattr(args, 'github_enterprise_url', None),
            display_name=display_name,
            branch=getattr(args, 'github_branch', 'gh-pages')
        )
        
        if success:
            print("✅ Dashboard publishing successful")
        else:
            print("❌ Dashboard publishing failed", file=sys.stderr)
            
        return success
    except Exception as e:
        print(f"❌ Dashboard publishing error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return False
    
    return success


def main():
    """Main CLI entry point"""
    parser = create_argument_parser()
    args = parser.parse_args()
    
    try:        
        # Check if apply mode is requested
        if getattr(args, 'apply_mode', False):
            return handle_terraform_apply_mode(args)
        
        # Handle terraform exit codes and validate input accordingly
        terraform_exit_code = getattr(args, 'terraform_exit_code', None)
        
        if terraform_exit_code == 1:
            # For terraform errors, plan file might not exist - that's OK
            return handle_terraform_error(args)
        elif terraform_exit_code == 0:
            # For no changes, use special handling that doesn't require resource_changes
            return handle_no_changes_scenario(args)
        
        # For normal operation (terraform_exit_code == 2 or None), require plan file
        if not args.plan_file:
            parser.print_help()
            return 1
        
        if not os.path.exists(args.plan_file):
            print(f"Error: Plan file '{args.plan_file}' not found.", file=sys.stderr)
            return 1
        
        # Add verbose logging for terraform exit code 2
        if terraform_exit_code == 2:
            print(f"🔄 Handling Terraform Changes Scenario (exit code 2)...")
        
        # Load configuration file if provided
        config = {}
        if args.config:
            if not os.path.exists(args.config):
                print(f"Error: Config file '{args.config}' not found.", file=sys.stderr)
                return 1
            try:
                import json
                with open(args.config, 'r') as f:
                    config = json.load(f)
                print(f"📋 Loaded configuration from: {args.config}")
            except Exception as e:
                print(f"Error: Failed to load config file: {e}", file=sys.stderr)
                return 1
        
        # Add build_url from CLI if provided
        if args.build_url:
            config['build_url'] = args.build_url
        # --theme CLI flag overrides config file
        if getattr(args, 'theme', None):
            config['theme'] = args.theme

        # Add debug_json flag to config
        config['debug_json'] = getattr(args, 'debug_json', False)
        
        # Sanitize build name for URL and file system safety
        original_build_name = args.build_name
        sanitized_build_name = sanitize_build_name(args.build_name)
        
        # Show sanitization if it changed the name
        if sanitized_build_name != original_build_name:
            print(f"🔧 Sanitized build name: '{original_build_name}' → '{sanitized_build_name}'")
        
        # Generate display name and output filename
        file_name = sanitized_build_name
        display_name = args.display_name or original_build_name  # Use original for display
        output_file = f"{file_name}.html"
        
        # Process terraform logs if provided
        log_file_available = False
        if args.stdout_tf_log:
            log_output_file = f"{file_name}.log"
            log_file_available = process_terraform_logs(args.stdout_tf_log, log_output_file)
            embed_log(args, config, log_output_file, log_file_available)
        
        # Process the plan
        print(f"🏗️ Processing terraform plan: {args.plan_file}")
        
        # Parse the plan
        print("📖 Parsing terraform plan JSON...")
        parser_instance = TerraformPlanParser()
        plan = parser_instance.parse_file(args.plan_file)
        
        # Analyze the plan
        print("🔍 Analyzing plan changes...")
        analyzer = PlanAnalyzer()
        analysis = analyzer.analyze(plan)
        
        # Generate HTML report
        print("🎨 Generating HTML report...")
        generator = HTMLGenerator()
        
        html_content = generator.generate_report(
            analysis, 
            plan_name=display_name,
            output_file=output_file,
            config=config,
            log_file_available=log_file_available
        )
        
        # Print summary
        print_summary(analysis, output_file, args)
        
        # Handle object storage uploads if requested
        storage_urls = handle_object_storage_uploads(
            html_content, args, output_file, args.plan_file,
            log_file=log_output_file if log_file_available else None,
            rebuild_html=lambda log_url: generator.generate_report(
                analysis,
                plan_name=display_name,
                output_file=None,  # keep the local copy relative/portable
                config={**config, 'log_url': log_url},
                log_file_available=log_file_available,
            ),
        )

        # Handle GitHub Pages upload if requested
        if args.github_repo:
            # Get the JSON URL that will be constructed by the upload function
            sanitized_build_name = sanitize_build_name(args.build_name)
            
            # Determine GitHub Pages URL
            if args.github_enterprise_url:
                pages_url = f"{args.github_enterprise_url.replace('https://', 'https://pages.')}/{args.github_repo}"
            else:
                owner, repo = args.github_repo.split('/', 1)
                pages_url = f"https://{owner}.github.io/{repo}"
            
            # Construct JSON URL using the same logic as upload_to_github_pages
            if args.folder:
                json_url = f"{pages_url}/{args.folder}/json_plan/{sanitized_build_name}.json"
            else:
                json_url = f"{pages_url}/json_plan/{sanitized_build_name}.json"
            
            # Add JSON URL to config and regenerate HTML with the proper link
            config['json_url'] = json_url
            
            # Regenerate HTML with the JSON URL included
            html_content = generator.generate_report(
                analysis, 
                plan_name=display_name,
                output_file=output_file,
                config=config,
                log_file_available=log_file_available
            )
            
            pages_urls = upload_to_github_pages(html_content, args, output_file, args.plan_file, display_name)
        else:
            pages_urls = ReportUrls()

        html_url = finalize_report(args, output_file, storage_urls, pages_urls)

        # Handle dashboard publishing if dashboard-repo is specified
        if getattr(args, 'dashboard_repo', None):
            publish_to_dashboard_wrapper(args, sanitized_build_name, display_name, html_url)
        
        return 0
        
    except KeyboardInterrupt:
        print("\n❌ Operation cancelled by user.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"❌ Error: {str(e)}", file=sys.stderr)
        if args.debug:
            import traceback
            traceback.print_exc()
        return 1


def create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser"""
    parser = argparse.ArgumentParser(
        prog="tofui",
        description="Generate beautiful, interactive HTML reports from terraform JSON plans",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  terraform plan -out=plan.tfplan
  terraform show -json plan.tfplan > plan.json
  tofui plan.json --build-name "deploy-${BUILD_ID}"

  # Handle terraform planning errors  
  terraform plan -out=plan.tfplan -detailed-exitcode 2>&1 | tee plan.log
  if [ $? -eq 1 ]; then
    tofui --terraform-exit-code 1 --build-name "failed-${BUILD_ID}" < plan.log
  fi

  # Include terraform logs in reports
  terraform plan -out=plan.tfplan 2>&1 | tee terraform.log
  terraform show -json plan.tfplan > plan.json
  tofui plan.json --stdout-tf-log terraform.log --build-name "deploy-${BUILD_ID}"

  # Handle successful plans with no changes
  terraform plan -out=plan.tfplan -detailed-exitcode
  if [ $? -eq 0 ]; then
    terraform show -json plan.tfplan > plan.json
    tofui plan.json --terraform-exit-code 0 --build-name "no-changes-${BUILD_ID}"
  fi

  # Handle normal plans with changes
  terraform plan -out=plan.tfplan -detailed-exitcode
  if [ $? -eq 2 ]; then
    terraform show -json plan.tfplan > plan.json
    tofui plan.json --terraform-exit-code 2 --build-name "deploy-${BUILD_ID}"
  fi

  # Complete CI/CD error handling pattern
  set +e  # Don't exit on terraform errors
  terraform plan -out=plan.tfplan -detailed-exitcode 2>&1 | tee terraform.log
  TERRAFORM_EXIT_CODE=$?
  case $TERRAFORM_EXIT_CODE in
    0) terraform show -json plan.tfplan > plan.json
       tofui plan.json --terraform-exit-code 0 --stdout-tf-log terraform.log --build-name "no-changes-${BUILD_NUMBER}" ;;
    1) tofui --terraform-exit-code 1 --stdout-tf-log terraform.log --build-name "error-${BUILD_NUMBER}" < terraform.log ;;
    2) terraform show -json plan.tfplan > plan.json
       tofui plan.json --terraform-exit-code 2 --stdout-tf-log terraform.log --build-name "changes-${BUILD_NUMBER}" ;;
  esac

  # Upload to S3 (prints a presigned URL, valid 7d by default)
  tofui plan.json --build-name "staging-${BUILD_ID}" --s3-bucket my-reports --s3-prefix reports/

  # Upload to a private GCS bucket and print a signed URL (needs: pip install 'tofui[gcs]')
  # The terraform log is uploaded and signed alongside the report automatically.
  tofui plan.json --build-name "pr-${PR_NUMBER}-${GITHUB_SHA}" \
    --stdout-tf-log terraform.log \
    --gcs-bucket my-project-tf-plan-reports --gcs-prefix "plans/pr-${PR_NUMBER}" \
    --signed-url-expiry 7d

  # Public bucket: skip signing and print the plain object URL
  tofui plan.json --build-name "staging-${BUILD_ID}" --s3-bucket my-public-reports --no-signed-url

  # GitHub Pages upload
  tofui plan.json --build-name "production-${CI_BUILD_NUMBER}" --github-repo "owner/repo"

  # With configuration and verbose output
  tofui plan.json --build-name "dev-${COMMIT_SHA:0:8}" --display-name "Dev Environment" --config tofui-config.json --verbose
        """
    )
    
    # Main arguments
    parser.add_argument(
        "plan_file",
        nargs="?",
        help="Path to terraform plan JSON file (from 'terraform show -json plan.tfplan'). Not required in --apply-mode."
    )
    
    parser.add_argument(
        "--build-name", "-n",
        required=True,
        help="Name for the build/report (use dynamic values like ${BUILD_ID} to prevent overwrites)"
    )
    
    parser.add_argument(
        "--display-name", "--displayname", "-d",
        help="Display name shown in the report title (defaults to --name if not provided)"
    )
    
    parser.add_argument(
        "--build-url", "--build-link", 
        help="Build URL to display in report footer"
    )
    
    parser.add_argument(
        "--config", "-c",
        help="Path to configuration JSON file"
    )

    parser.add_argument(
        "--theme",
        choices=["auto", *HTMLGenerator.THEMES],
        help=(
            "Report colour theme. "
            "'maze-auto' (default) follows the Maze UI postMessage + OS preference; "
            "'maze-dark' / 'maze-light' are static Maze-native palettes; "
            "'light' is the legacy tofUI light palette; "
            "'colorful' uses the v1.5 colours with a header coloured by result "
            "(yellow changes, green no changes, red errors, purple apply) and follows "
            "light/dark like maze-auto; 'colorful-light' / 'colorful-dark' are static. "
            "Overrides the 'theme' key in the config file."
        )
    )
    
    parser.add_argument(
        "--terraform-exit-code",
        type=int,
        choices=[0, 1, 2],
        help="Terraform exit code (0=no changes, 1=error, 2=changes). When set to 1, generates an error report even if plan file is missing/invalid. Automatically extracts and displays terraform errors in a formatted terminal view."
    )
    
    parser.add_argument(
        "--stdout-tf-log",
        help="Terraform stdout log file or '-' for stdin. Creates a separate .log file for dynamic loading in the HTML report."
    )
    
    parser.add_argument(
        "--embed-log",
        action="store_true",
        help="Embed the log in the HTML so the report is one self-contained file (use when sharing it as a download or CI artifact)."
    )

    parser.add_argument(
        "--apply-mode",
        action="store_true",
        help="Generate apply report based on terraform apply logs and exit code instead of plan JSON. Requires --stdout-tf-log and --terraform-exit-code."
    )

    # Applies to every backend, so it sits outside the per-backend groups —
    # listing it under "GitHub Pages Options" is what made it look, and behave,
    # like a Pages-only flag.
    parser.add_argument(
        "--export-vars-file",
        help=(
            "File to write environment variable exports to (e.g. 'tofui_vars.sh'). "
            "Source it in a CI script to get TOFUI_HTML_URL, TOFUI_JSON_URL, "
            "TOFUI_LOG_URL and TOFUI_HTML_FILE. Written for every backend, and "
            "with no backend at all — unpublished values are exported empty."
        )
    )

    # S3 options
    s3_group = parser.add_argument_group("S3 Upload Options")
    s3_group.add_argument(
        "--s3-bucket",
        help="S3 bucket name to upload the report to"
    )
    
    s3_group.add_argument(
        "--s3-prefix",
        default="",
        help="S3 key prefix (default: root of bucket)"
    )
    
    s3_group.add_argument(
        "--s3-region",
        default="us-east-1",
        help="AWS region (default: us-east-1)"
    )

    s3_group.add_argument(
        "--s3-endpoint-url",
        help="Endpoint of an S3-compatible store, e.g. Cloudflare R2, Backblaze B2 or MinIO (default: AWS S3)"
    )

    # GCS options
    gcs_group = parser.add_argument_group("Google Cloud Storage Upload Options")
    gcs_group.add_argument(
        "--gcs-bucket",
        help="GCS bucket name to upload the report to (bucket can be private)"
    )

    gcs_group.add_argument(
        "--gcs-prefix",
        default="",
        help="GCS object prefix (default: root of bucket)"
    )

    gcs_group.add_argument(
        "--gcs-project",
        help="GCP project ID (defaults to the project of the active credentials)"
    )

    # Signed URL options (shared by S3 and GCS)
    signing_group = parser.add_argument_group("Signed URL Options (S3 and GCS)")
    signing_group.add_argument(
        "--signed-url-expiry",
        type=parse_duration,
        default="7d",
        metavar="DURATION",
        help="How long the signed URL stays valid, e.g. '7d', '2h', '3600' (default: 7d, which is the maximum both providers allow)"
    )

    signing_group.add_argument(
        "--no-signed-url",
        dest="signed_url",
        action="store_false",
        help="Print the plain object URL instead of a signed one (only useful for a public bucket)"
    )

    # GitHub Pages options
    github_group = parser.add_argument_group("GitHub Pages Options")
    github_group.add_argument(
        "--github-repo",
        help="GitHub repository (owner/repo) to upload the report to GitHub Pages"
    )
    
    github_group.add_argument(
        "--github-token",
        help="GitHub Personal Access Token (default: uses GITHUB_TOKEN environment variable)"
    )

    github_group.add_argument(
        "--folder",
        help="Optional folder name for organizing reports (if not provided, reports go to repository root)"
    )
    
    github_group.add_argument(
        "--github-branch",
        default="gh-pages",
        help="GitHub branch to upload reports to (default: gh-pages)"
    )
    
    github_group.add_argument(
        "--github-enterprise-url",
        help="GitHub Enterprise base URL (e.g., 'https://github.ibm.com')"
    )
    
    # Dashboard publishing options
    dashboard_group = parser.add_argument_group("Dashboard Publishing Options")
    
    dashboard_group.add_argument(
        "--dashboard-repo",
        help="Dashboard repository (owner/repo) where reports are tracked. When specified, automatically enables dashboard publishing."
    )
    
    dashboard_group.add_argument(
        "--status",
        action="append",
        help="Status indicator in format type:code (e.g., terraform_plan:2, tfsec:0). Can be specified multiple times."
    )
    
    # Output options
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show verbose output"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show debug information and stack traces"
    )
    
    parser.add_argument(
        "--debug-json",
        action="store_true",
        help="Include JSON plan file in uploads and add JSON link to report footer (useful for debugging)"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version=f'tofUI {__version__}',
        help="Show version information"
    )
    
    return parser


def print_apply_summary(apply_result, output_file: str, args):
    """Print a summary of the generated apply report"""
    from .apply_parser import ApplyResult
    
    print("\n✅ Apply report generated successfully!")
    print(f"📄 Output: {output_file}")
    
    # Print result status
    if apply_result.result == ApplyResult.SUCCESS_WITH_CHANGES:
        print("🎉 Apply completed successfully with changes")
    elif apply_result.result == ApplyResult.SUCCESS_NO_CHANGES:
        print("✅ Apply completed successfully with no changes")
    elif apply_result.result == ApplyResult.FAILED:
        print("❌ Apply failed")
    else:
        print("❓ Apply completed with unknown status")
    
    # Print statistics if available
    if apply_result.statistics:
        stats = apply_result.statistics
        if stats.resources_created or stats.resources_modified or stats.resources_destroyed:
            print(f"📊 Summary: {stats.resources_created} created, {stats.resources_modified} modified, {stats.resources_destroyed} destroyed")
        
        if hasattr(stats, 'resources_total') and stats.resources_total:
            print(f"📈 Total resources: {stats.resources_total}")
    
    # Print timing if available
    if apply_result.timing and apply_result.timing.total_duration:
        print(f"⏱️ Duration: {apply_result.timing.total_duration}")
    
    # Print errors if any
    if apply_result.errors:
        print(f"⚠️ Errors: {len(apply_result.errors)} error(s) encountered")
        if args.verbose:
            for error in apply_result.errors[:3]:  # Show first 3 errors
                print(f"  • {error.message}")
            if len(apply_result.errors) > 3:
                print(f"  • ... and {len(apply_result.errors) - 3} more errors")


def print_summary(analysis, output_file: str, args):
    """Print a summary of the generated report"""
    summary = analysis.plan.summary
    
    print("\n✅ Report generated successfully!")
    print(f"📄 Output: {output_file}")
    
    if summary.has_changes:
        print(f"📊 Summary: {summary.create} to create, {summary.update} to update, {summary.delete} to delete")
        print(f"📈 Total resources: {analysis.total_resources}")
        
        if args.verbose:
            # Show resource type breakdown
            print("\n📋 Resource Types:")
            for group in analysis.resource_groups:
                action_summary = []
                for action, count in group.action_counts.items():
                    action_summary.append(f"{count} {action.value}")
                print(f"  • {group.resource_type}: {', '.join(action_summary)}")
    else:
        print("📊 Summary: No changes planned")
    
    print(f"\n🌐 Open in browser: file://{os.path.abspath(output_file)}")

# Both S3 (SigV4) and GCS (v4) refuse to sign a URL valid for longer than 7 days.
MAX_SIGNED_URL_SECONDS = 7 * 24 * 3600


def require_extra(module: str, extra: str, feature: str) -> bool:
    """Report whether an optional dependency is installed, naming the extra.

    Publishing backends are opt-in extras, so a plain install can reach one of
    these paths; say which extra provides it rather than raising ImportError.
    """
    import importlib

    try:
        importlib.import_module(module)
        return True
    except ImportError:
        print(
            f"❌ Error: {feature} requires the '{module}' package. "
            f"Install it with: pip install 'tofui[{extra}]'",
            file=sys.stderr,
        )
        return False


def parse_duration(value: str) -> int:
    """Parse a duration like '7d', '2h', '30m', '3600' into seconds."""
    text = str(value).strip().lower()
    if not text:
        raise argparse.ArgumentTypeError("Duration cannot be empty")

    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    multiplier = 1
    if text[-1] in units:
        multiplier = units[text[-1]]
        text = text[:-1]

    try:
        amount = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid duration: {value!r}. Use forms like '7d', '2h', '30m', or '3600'."
        )

    seconds = int(amount * multiplier)
    if seconds <= 0:
        raise argparse.ArgumentTypeError(f"Duration must be positive, got {value!r}")
    if seconds > MAX_SIGNED_URL_SECONDS:
        raise argparse.ArgumentTypeError(
            f"Duration {value!r} exceeds the 7d maximum for signed URLs."
        )
    return seconds


def _object_keys(args, local_file: str, prefix: str):
    """Return (html_key, json_key, log_key) for an upload, honouring an optional prefix."""
    base_name = os.path.splitext(os.path.basename(local_file))[0]
    clean = prefix.strip("/") if prefix else ""
    if clean:
        base_name = f"{clean}/{base_name}"
    return f"{base_name}.html", f"{base_name}.json", f"{base_name}.log"


def handle_object_storage_uploads(
    html_content: str,
    args,
    local_file: str,
    plan_file: str,
    log_file: Optional[str] = None,
    rebuild_html=None,
) -> ReportUrls:
    """Run whichever object-storage uploads were requested.

    Returns the URLs to advertise, preferring GCS when both are configured.
    """
    s3_urls = ReportUrls()
    if getattr(args, "s3_bucket", None):
        s3_urls = upload_to_s3(html_content, args, local_file, plan_file, log_file, rebuild_html)

    gcs_urls = ReportUrls()
    if getattr(args, "gcs_bucket", None):
        gcs_urls = upload_to_gcs(html_content, args, local_file, plan_file, log_file, rebuild_html)

    return gcs_urls or s3_urls


def finalize_report(args, output_file: str, storage_urls: ReportUrls, pages_urls: ReportUrls) -> str:
    """Settle on the URLs to advertise and export them if asked.

    Every publishing path ends here — no backend, S3, GCS or GitHub Pages — so
    --export-vars-file always produces a file. It used to be written only inside
    the GitHub Pages branch, which meant `source tofui_vars.sh` in an S3 or GCS
    pipeline died with "No such file or directory" even though the upload had
    succeeded.

    Returns the report URL, for the dashboard publisher.
    """
    urls = pages_urls or storage_urls

    if getattr(args, "export_vars_file", None):
        write_export_vars_file(args.export_vars_file, urls, os.path.abspath(output_file))

    return urls.html


def upload_to_s3(
    html_content: str,
    args,
    local_file: str,
    plan_file: str,
    log_file: Optional[str] = None,
    rebuild_html=None,
) -> ReportUrls:
    """Upload the HTML report (plus the log, and optionally the JSON plan) to S3.

    Returns the URLs to the uploaded artefacts (presigned unless signing is
    disabled), or an empty ReportUrls on failure.
    """
    try:
        import boto3
        from botocore.config import Config
        from botocore.exceptions import NoCredentialsError, ClientError
    except ImportError:
        print(
            "❌ Error: S3 upload requires the 'boto3' package. "
            "Install it with: pip install 'tofui[s3]'",
            file=sys.stderr,
        )
        return ReportUrls()

    try:
        print("☁️ Uploading to S3...")

        # Pin SigV4: boto3 still defaults to SigV2 presigning for S3 in some
        # regions, and regions launched after 2014 reject SigV2 outright.
        endpoint = (getattr(args, 's3_endpoint_url', None) or '').rstrip('/')
        client_options = {'signature_version': 's3v4'}
        if endpoint:
            client_options['s3'] = {'addressing_style': 'path'}
        try:
            # Newer botocore adds checksum headers some S3-compatible stores reject.
            client_config = Config(request_checksum_calculation='when_required', **client_options)
        except TypeError:  # older botocore: no such option, and no such headers
            client_config = Config(**client_options)
        s3_client = boto3.client(
            's3',
            region_name=args.s3_region,
            endpoint_url=endpoint or None,
            config=client_config,
        )
        base_url = (
            f"{endpoint}/{args.s3_bucket}" if endpoint
            else f"https://{args.s3_bucket}.s3.{args.s3_region}.amazonaws.com"
        )

        html_key, json_key, log_key = _object_keys(args, local_file, args.s3_prefix)

        signing = getattr(args, 'signed_url', True)
        expiry = getattr(args, 'signed_url_expiry', MAX_SIGNED_URL_SECONDS)
        log_url = ""
        json_url = ""

        # The log must be uploaded and signed before the HTML is rebuilt, because
        # the report fetches the log at runtime and a signed URL cannot be
        # guessed from a relative path.
        if log_file and os.path.exists(log_file):
            with open(log_file, 'rb') as f:
                s3_client.put_object(
                    Bucket=args.s3_bucket,
                    Key=log_key,
                    Body=f.read(),
                    ContentType='text/plain; charset=utf-8',
                    CacheControl='max-age=3600'
                )
            print(f"✅ Terraform log uploaded to S3: s3://{args.s3_bucket}/{log_key}")

            log_url = f"{base_url}/{log_key}"
            if signing:
                log_url = s3_client.generate_presigned_url(
                    'get_object',
                    Params={
                        'Bucket': args.s3_bucket,
                        'Key': log_key,
                        'ResponseContentType': 'text/plain; charset=utf-8',
                    },
                    ExpiresIn=expiry,
                )
            if rebuild_html:
                html_content = rebuild_html(log_url)

        # Content-Type matters: without it the browser downloads the report (or
        # renders it as plain text) instead of displaying it.
        s3_client.put_object(
            Bucket=args.s3_bucket,
            Key=html_key,
            Body=html_content.encode('utf-8'),
            ContentType='text/html; charset=utf-8',
            CacheControl='max-age=3600'
        )

        html_s3_url = f"{base_url}/{html_key}"
        print(f"✅ HTML report uploaded to S3: s3://{args.s3_bucket}/{html_key}")

        report_url = html_s3_url
        if signing:
            report_url = s3_client.generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': args.s3_bucket,
                    'Key': html_key,
                    'ResponseContentType': 'text/html; charset=utf-8',
                },
                ExpiresIn=expiry,
            )
            print(f"🔗 Signed URL (valid {format_duration(expiry)}): {report_url}")
        else:
            print(f"🔗 URL: {report_url}")

        # Only upload JSON if debug-json flag is provided
        if getattr(args, 'debug_json', False):
            # Upload JSON plan file
            with open(plan_file, 'rb') as f:
                s3_client.put_object(
                    Bucket=args.s3_bucket,
                    Key=json_key,
                    Body=f.read(),
                    ContentType='application/json',
                    CacheControl='max-age=3600'
                )

            print(f"✅ JSON plan uploaded to S3: s3://{args.s3_bucket}/{json_key}")

            json_url = f"{base_url}/{json_key}"
            if signing:
                json_url = s3_client.generate_presigned_url(
                    'get_object',
                    Params={
                        'Bucket': args.s3_bucket,
                        'Key': json_key,
                        'ResponseContentType': 'application/json',
                    },
                    ExpiresIn=expiry,
                )
        else:
            print("ℹ️  JSON upload skipped (use --debug-json to include)")

        # If bucket has website hosting, also show website URL for HTML
        try:
            if not endpoint:
                s3_client.get_bucket_website(Bucket=args.s3_bucket)
                website_url = f"http://{args.s3_bucket}.s3-website-{args.s3_region}.amazonaws.com/{html_key}"
                print(f"🌐 Website URL: {website_url}")
        except ClientError:
            # Website hosting not enabled, just show the regular S3 URL
            pass

        return ReportUrls(html=report_url, json=json_url, log=log_url)

    except NoCredentialsError:
        print("❌ Error: AWS credentials not found. Configure with 'aws configure' or set environment variables.", file=sys.stderr)
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchBucket':
            print(f"❌ Error: S3 bucket '{args.s3_bucket}' does not exist.", file=sys.stderr)
        elif error_code == 'AccessDenied':
            print(f"❌ Error: Access denied to S3 bucket '{args.s3_bucket}'.", file=sys.stderr)
        else:
            print(f"❌ Error uploading to S3: {e}", file=sys.stderr)
    except Exception as e:
        print(f"❌ Error uploading to S3: {e}", file=sys.stderr)

    return ReportUrls()


def format_duration(seconds: int) -> str:
    """Render a second count as a compact human duration (e.g. '7d', '90m')."""
    for unit_seconds, suffix in ((86400, "d"), (3600, "h"), (60, "m")):
        if seconds % unit_seconds == 0 and seconds >= unit_seconds:
            return f"{seconds // unit_seconds}{suffix}"
    return f"{seconds}s"


def _gcs_signed_url(blob, expiry: int, content_type: str = "text/html; charset=utf-8") -> Optional[str]:
    """Sign a GCS URL, falling back to IAM signing when credentials lack a key.

    A service-account JSON key can sign locally. Workload Identity / ADC tokens
    cannot, and need roles/iam.serviceAccountTokenCreator to sign via the IAM API.
    """
    from datetime import timedelta

    try:
        return blob.generate_signed_url(
            version="v4",
            expiration=timedelta(seconds=expiry),
            method="GET",
            response_type=content_type,
        )
    except Exception as local_error:
        try:
            import google.auth
            import google.auth.transport.requests

            credentials, _ = google.auth.default()
            auth_request = google.auth.transport.requests.Request()
            credentials.refresh(auth_request)
            service_account_email = getattr(credentials, "service_account_email", None)
            if not service_account_email:
                raise local_error

            return blob.generate_signed_url(
                version="v4",
                expiration=timedelta(seconds=expiry),
                method="GET",
                response_type=content_type,
                service_account_email=service_account_email,
                access_token=credentials.token,
            )
        except Exception:
            print(
                "⚠️  Could not sign the GCS URL. Use a service-account key "
                "(GOOGLE_APPLICATION_CREDENTIALS), or grant the active identity "
                "roles/iam.serviceAccountTokenCreator on itself to sign via the "
                f"IAM API. Cause: {local_error}",
                file=sys.stderr,
            )
            return None


def upload_to_gcs(
    html_content: str,
    args,
    local_file: str,
    plan_file: str,
    log_file: Optional[str] = None,
    rebuild_html=None,
) -> ReportUrls:
    """Upload the HTML report (plus the log, and optionally the JSON plan) to GCS.

    Returns the URLs to the uploaded artefacts (signed unless signing is
    disabled), or an empty ReportUrls on failure.
    """
    try:
        from google.cloud import storage
        from google.api_core import exceptions as gcs_exceptions
    except ImportError:
        print(
            "❌ Error: GCS upload requires the 'google-cloud-storage' package. "
            "Install it with: pip install 'tofui[gcs]'",
            file=sys.stderr,
        )
        return ReportUrls()

    try:
        print("☁️ Uploading to GCS...")

        client = storage.Client(project=getattr(args, "gcs_project", None) or None)
        bucket = client.bucket(args.gcs_bucket)

        html_key, json_key, log_key = _object_keys(args, local_file, args.gcs_prefix)

        signing = getattr(args, "signed_url", True)
        expiry = getattr(args, "signed_url_expiry", MAX_SIGNED_URL_SECONDS)
        log_url = ""
        json_url = ""

        # The log must be uploaded and signed before the HTML is rebuilt, because
        # the report fetches the log at runtime and a signed URL cannot be
        # guessed from a relative path.
        if log_file and os.path.exists(log_file):
            log_blob = bucket.blob(log_key)
            log_blob.cache_control = "max-age=3600"
            with open(log_file, "rb") as f:
                log_blob.upload_from_file(f, content_type="text/plain; charset=utf-8")
            print(f"✅ Terraform log uploaded to GCS: gs://{args.gcs_bucket}/{log_key}")

            log_url = f"https://storage.googleapis.com/{args.gcs_bucket}/{log_key}"
            if signing:
                signed_log = _gcs_signed_url(log_blob, expiry, content_type="text/plain; charset=utf-8")
                if signed_log:
                    log_url = signed_log
            if rebuild_html:
                html_content = rebuild_html(log_url)

        # GCS serves objects with X-Content-Type-Options: nosniff, so an absent or
        # wrong content type shows raw source instead of the rendered report.
        blob = bucket.blob(html_key)
        blob.cache_control = "max-age=3600"
        blob.upload_from_string(
            html_content.encode("utf-8"),
            content_type="text/html; charset=utf-8",
        )
        print(f"✅ HTML report uploaded to GCS: gs://{args.gcs_bucket}/{html_key}")

        report_url = f"https://storage.googleapis.com/{args.gcs_bucket}/{html_key}"
        if signing:
            signed = _gcs_signed_url(blob, expiry)
            if signed:
                report_url = signed
                print(f"🔗 Signed URL (valid {format_duration(expiry)}): {report_url}")
            else:
                print(f"🔗 URL (unsigned, requires bucket access): {report_url}")
        else:
            print(f"🔗 URL: {report_url}")

        if getattr(args, "debug_json", False):
            json_blob = bucket.blob(json_key)
            json_blob.cache_control = "max-age=3600"
            with open(plan_file, "rb") as f:
                json_blob.upload_from_file(f, content_type="application/json")
            print(f"✅ JSON plan uploaded to GCS: gs://{args.gcs_bucket}/{json_key}")

            json_url = f"https://storage.googleapis.com/{args.gcs_bucket}/{json_key}"
            if signing:
                signed_json = _gcs_signed_url(json_blob, expiry, content_type="application/json")
                if signed_json:
                    json_url = signed_json
        else:
            print("ℹ️  JSON upload skipped (use --debug-json to include)")

        return ReportUrls(html=report_url, json=json_url, log=log_url)

    except gcs_exceptions.NotFound:
        print(f"❌ Error: GCS bucket '{args.gcs_bucket}' does not exist.", file=sys.stderr)
    except gcs_exceptions.Forbidden:
        print(
            f"❌ Error: Access denied to GCS bucket '{args.gcs_bucket}'. The identity "
            "needs roles/storage.objectAdmin on the bucket.",
            file=sys.stderr,
        )
    except Exception as e:
        print(f"❌ Error uploading to GCS: {e}", file=sys.stderr)

    return ReportUrls()

def get_github_pages_url(owner: str, repo: str, headers: dict, api_base_url: str) -> Optional[str]:
    """Get GitHub Pages URL for the repository using the API"""
    import requests
    
    try:
        # Try to get the Pages configuration from the API
        response = requests.get(f"{api_base_url}/repos/{owner}/{repo}/pages", headers=headers)
        
        if response.status_code == 200:
            pages_data = response.json()
            if 'html_url' in pages_data:
                # Return the actual Pages URL from the API
                return pages_data['html_url'].rstrip('/')
        
        # If we get here, the API call failed or didn't return the expected data
        return None
    except Exception as e:
        print(f"⚠️ Warning: Could not retrieve GitHub Pages URL: {e}")
        return None

def write_export_vars_file(file_path: str, urls: ReportUrls, local_file: str = ""):
    """Write environment variable exports to a file.

    Every variable is written unconditionally, empty when that artefact was not
    published. Skipping the empty ones would leave a sourcing script to trip
    over an unset variable under `set -u`, which is exactly the shape of CI that
    sources this file.

    TOFUI_HTML_FILE is the local report on disk. It is the only value present
    when no publishing backend ran, which is what makes this flag useful in the
    dependency-free base install.
    """
    import os

    try:
        # Create the export file content
        export_content = f"""#!/bin/bash
# Generated by tofUI - Environment Variables
# Source this file to set TOFUI_HTML_URL, TOFUI_JSON_URL, TOFUI_LOG_URL and
# TOFUI_HTML_FILE variables. Values are empty when not published.
#
# Usage: source {os.path.basename(file_path)}

export TOFUI_HTML_URL='{urls.html}'
export TOFUI_JSON_URL='{urls.json}'
export TOFUI_LOG_URL='{urls.log}'
export TOFUI_HTML_FILE='{local_file}'
"""

        export_content += "\n"

        # Write the file
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(export_content)
        
        # Make file executable
        os.chmod(file_path, 0o755)
        
        print(f"📝 Environment variables written to: {file_path}")
        print(f"🔧 Usage: source {file_path}")
        
        return True
        
    except Exception as e:
        print(f"⚠️  Warning: Could not write export vars file '{file_path}': {e}")
        return False


def upload_to_github_pages(html_content: str, args, local_file: str, plan_file: str, display_name: str) -> ReportUrls:
    """Upload the HTML report and JSON plan to GitHub Pages

    Returns:
        ReportUrls: The published URLs if successful, an empty ReportUrls otherwise
    """
    if not require_extra("requests", "ghpages", "GitHub Pages publishing"):
        return ReportUrls()

    try:
        import requests
        import json
        import base64
        from datetime import datetime
    except ImportError:
        print("❌ Error: requests is required for GitHub Pages upload. Install with: pip install tofui[ghpages]", file=sys.stderr)
        return ReportUrls()
    
    try:
        print("🐙 Uploading to GitHub Pages...")
        
        # Get GitHub token
        github_token = args.github_token or os.getenv('GITHUB_TOKEN')
        if not github_token:
            print("❌ Error: GitHub token not found. Use --github-token or set GITHUB_TOKEN environment variable.", file=sys.stderr)
            return ReportUrls()
        
        # Parse repository
        if '/' not in args.github_repo:
            print("❌ Error: GitHub repository must be in format 'owner/repo'", file=sys.stderr)
            return ReportUrls()
            
        owner, repo = args.github_repo.split('/', 1)
        
        # Determine API and Pages URLs based on enterprise URL if provided
        if args.github_enterprise_url:
            enterprise_url = args.github_enterprise_url.rstrip('/')
            api_base_url = f"{enterprise_url}/api/v3"
            # We'll detect pages_url from API
            print(f"DEBUG - GitHub Enterprise URL: {enterprise_url}")
            print(f"DEBUG - Using API URL: {api_base_url}")
        else:
            # Default to public GitHub
            api_base_url = "https://api.github.com"
            print(f"DEBUG - Using public GitHub API URL: {api_base_url}")
        
        # GitHub API headers
        headers = {
            'Authorization': f'token {github_token}',
            'Accept': 'application/vnd.github.v3+json',
            'Content-Type': 'application/json'
        }
        
        # Get Pages URL from GitHub API
        pages_url = get_github_pages_url(owner, repo, headers, api_base_url)
        if not pages_url:
            # Fallback - construct pages URL based on standard pattern
            if args.github_enterprise_url:
                pages_url = f"{args.github_enterprise_url.replace('https://', 'https://pages.')}/{owner}/{repo}"
            else:
                pages_url = f"https://{owner}.github.io/{repo}"
            print(f"DEBUG - Using fallback Pages URL: {pages_url}")
        else:
            print(f"DEBUG - Found GitHub Pages URL: {pages_url}")
        
        # Use sanitized build name from local file name
        sanitized_build_name = os.path.splitext(os.path.basename(local_file))[0]
        
        # Upload the build files using the derived API URL
        success = upload_build_to_github(
            owner, repo, headers, args.folder, sanitized_build_name,
            html_content, plan_file, display_name, args.github_branch, api_base_url, 
            getattr(args, 'debug_json', False)
        )
        
        if success:
            # Construct final URLs with consistent logic
            if args.folder:
                html_url = f"{pages_url}/{args.folder}/html_report/{sanitized_build_name}.html"
                json_url = f"{pages_url}/{args.folder}/json_plan/{sanitized_build_name}.json"
                index_url = f"{pages_url}/{args.folder}/index.html"
            else:
                html_url = f"{pages_url}/html_report/{sanitized_build_name}.html"
                json_url = f"{pages_url}/json_plan/{sanitized_build_name}.json"
                index_url = f"{pages_url}/index.html"
            
            print(f"✅ HTML Report: {html_url}")
            if getattr(args, 'debug_json', False):
                print(f"✅ JSON Plan: {json_url}")
            else:
                print("ℹ️  JSON upload skipped (use --debug-json to include)")
            
            # Construct log URL
            if args.folder:
                log_url = f"{pages_url}/{args.folder}/logs/{sanitized_build_name}.log"
            else:
                log_url = f"{pages_url}/logs/{sanitized_build_name}.log"
            
            # Export URLs as environment variables for CI/CD integration
            print(f"\n📝 Environment Variables:")
            print(f"export TOFUI_HTML_URL='{html_url}'")
            print(f"export TOFUI_LOG_URL='{log_url}'")
            if getattr(args, 'debug_json', False):
                print(f"export TOFUI_JSON_URL='{json_url}'")

            # The vars file is written centrally in finalize_report(), so that
            # S3, GCS and the no-backend base install get one too.
            return ReportUrls(
                html=html_url,
                json=json_url if getattr(args, 'debug_json', False) else "",
                log=log_url,
            )
        else:
            return ReportUrls()

    except Exception as e:
        print(f"❌ Error uploading to GitHub Pages: {e}", file=sys.stderr)
        if hasattr(args, 'debug') and args.debug:
            import traceback
            traceback.print_exc()
        return ReportUrls()


def github_api_request_with_retry(url: str, headers: dict, data: dict, method: str = "PUT", max_retries: int = 12) -> tuple:
    """Make GitHub API request with exponential backoff retry logic"""
    import requests
    import json
    import time
    import random
    
    base_delay = 2.0  # Start with 2 seconds
    multiplier = 1.2  # Increase by 20% each time
    current_delay = base_delay
    total_wait_time = 0
    max_total_time = 60  # Maximum total wait time
    
    for attempt in range(1, max_retries + 1):
        try:
            print(f"🔄 API Request attempt {attempt}/{max_retries}: {method} {url}")
            
            if method.upper() == "PUT":
                response = requests.put(url, headers=headers, data=json.dumps(data))
            elif method.upper() == "GET":
                response = requests.get(url, headers=headers)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            print(f"📡 Response: {response.status_code} {response.reason}")
            
            # Check if request was successful
            if response.status_code in [200, 201]:
                if attempt > 1:
                    print(f"✅ GitHub API request succeeded on attempt {attempt}")
                return True, response
            elif response.status_code == 409:
                # Conflict - likely due to concurrent pipeline execution
                print(f"⚠️  GitHub API conflict (409) on attempt {attempt}/{max_retries}")
                print(f"📄 Response body: {response.text[:200]}...")
                if attempt == max_retries:
                    print(f"❌ Maximum retries ({max_retries}) reached for GitHub API request")
                    return False, response
            elif response.status_code in [500, 502, 503, 504]:
                # Server errors - retry
                print(f"⚠️  GitHub API server error ({response.status_code}) on attempt {attempt}/{max_retries}")
                if attempt == max_retries:
                    print(f"❌ Maximum retries ({max_retries}) reached for GitHub API request")
                    return False, response
            else:
                # Other errors - don't retry
                print(f"❌ GitHub API request failed with status {response.status_code}: {response.text}")
                return False, response
                
        except requests.exceptions.RequestException as e:
            print(f"⚠️  GitHub API request exception on attempt {attempt}/{max_retries}: {e}")
            if attempt == max_retries:
                print(f"❌ Maximum retries ({max_retries}) reached for GitHub API request")
                return False, None
        
        # Don't wait after the last attempt
        if attempt < max_retries:
            # Check if we would exceed maximum total wait time
            if total_wait_time + current_delay > max_total_time:
                print(f"⏱️ Maximum wait time ({max_total_time}s) would be exceeded, stopping retries")
                break
            
            # Add randomized jitter (±20%) to prevent thundering herd
            jitter = random.uniform(0.8, 1.2)
            actual_delay = current_delay * jitter
            
            print(f"⏳ Waiting {actual_delay:.1f}s before retry (attempt {attempt + 1}/{max_retries})")
            time.sleep(actual_delay)
            
            total_wait_time += actual_delay
            current_delay *= multiplier
    
    return False, None


def upload_build_to_github(owner: str, repo: str, headers: dict, folder: str, 
                            build_name: str, html_content: str, plan_file: str, 
                            display_name: str, branch: str, api_base_url: str = "https://api.github.com", 
                            debug_json: bool = False) -> bool:
    """Upload individual build files to GitHub repository"""
    import requests
    import base64
    import json
    
    api_base = f"{api_base_url}/repos/{owner}/{repo}/contents"
    
    try:
        # Handle build name conflicts with versioning  
        original_build_name = build_name
        version = 1
        while True:
            try:
                # Check if build already exists using new organized structure
                if folder:
                    check_url = f"{api_base}/{folder}/html_report/{build_name}.html?ref={branch}"
                else:
                    check_url = f"{api_base}/html_report/{build_name}.html?ref={branch}"
                response = requests.get(check_url, headers=headers)
                
                if response.status_code == 404:
                    # Build doesn't exist, we can use this name
                    break
                elif response.status_code == 200:
                    # Build exists, try versioned name
                    version += 1
                    build_name = f"{original_build_name}-v{version}"
                else:
                    # Some other error
                    response.raise_for_status()
            except requests.exceptions.RequestException:
                break
        
        if version > 1:
            print(f"⚠️  Build name conflict resolved: using '{build_name}' instead of '{original_build_name}'")
        
        # Construct paths using organized structure with html_report/json_plan/logs folders
        if folder:
            html_path = f"{folder}/html_report/{build_name}.html"
            json_path = f"{folder}/json_plan/{build_name}.json"
            log_path = f"{folder}/logs/{build_name}.log"
            upload_location = f"{folder}"
        else:
            html_path = f"html_report/{build_name}.html"
            json_path = f"json_plan/{build_name}.json" 
            log_path = f"logs/{build_name}.log"
            upload_location = "root"
        
        # Upload HTML report with retry logic
        html_data = {
            "message": f"Add tofUI report: {upload_location}",
            "content": base64.b64encode(html_content.encode('utf-8')).decode('ascii'),
            "branch": branch
        }
        
        print(f"📤 Uploading HTML report: {html_path}")
        success, response = github_api_request_with_retry(f"{api_base}/{html_path}", headers, html_data)
        if not success:
            print(f"❌ Failed to upload HTML report after all retries")
            return False
        
        # Only upload JSON plan if debug-json flag is provided
        if debug_json:
            # Upload JSON plan with retry logic
            with open(plan_file, 'rb') as f:
                plan_content = f.read()
            
            json_data = {
                "message": f"Add plan JSON: {upload_location}",
                "content": base64.b64encode(plan_content).decode('ascii'),
                "branch": branch
            }
            
            print(f"📤 Uploading JSON plan: {json_path}")
            success, response = github_api_request_with_retry(f"{api_base}/{json_path}", headers, json_data)
            if not success:
                print(f"❌ Failed to upload JSON plan after all retries")
                return False
        else:
            print("ℹ️  JSON upload skipped (use --debug-json to include)")
        
        # Upload log file if it exists
        log_file_path = f"{build_name}.log"
        if os.path.exists(log_file_path):
            try:
                with open(log_file_path, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                
                log_data = {
                    "message": f"Add log file: {upload_location}",
                    "content": base64.b64encode(log_content.encode('utf-8')).decode('ascii'),
                    "branch": branch
                }
                
                print(f"📤 Uploading log file: {log_path}")
                success, response = github_api_request_with_retry(f"{api_base}/{log_path}", headers, log_data)
                if success:
                    print(f"📋 Uploaded log file: {log_path}")
                else:
                    print(f"⚠️  Failed to upload log file: {log_path}")
            except Exception as e:
                print(f"⚠️  Warning: Could not upload log file: {e}")
        
        print(f"📁 Uploaded build: {upload_location}")
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error uploading build files: {e}")
        return False


def update_github_index(owner: str, repo: str, headers: dict, args, branch: str, api_base_url: str = "https://api.github.com"):
    """Update the main index.html page with batch listings"""
    import requests
    import json
    import base64
    from datetime import datetime
    
    api_base = f"{api_base_url}/repos/{owner}/{repo}/contents"
    
    try:
        # Load configuration for index limit
        index_limit = 30  # default
        if hasattr(args, 'config') and args.config:
            try:
                import json
                with open(args.config, 'r') as f:
                    config = json.load(f)
                    index_limit = config.get('global-index-limit', 30)
            except:
                pass  # Use default if config loading fails
        
        # Get current repository contents to find all batch folders
        response = requests.get(f"{api_base}?ref={branch}", headers=headers)
        response.raise_for_status()
        
        # Extract batch folders (directories that don't start with '.')
        batch_folders = []
        for item in response.json():
            if item['type'] == 'dir' and not item['name'].startswith('.') and item['name'] != 'index.html':
                batch_folders.append(item['name'])
        
        # Sort batch folders (newest first) and limit to configured amount
        batch_folders.sort(reverse=True)
        batch_folders = batch_folders[:index_limit]
        
        # Generate index HTML content
        index_html = generate_index_html(batch_folders, owner, repo, headers, branch, api_base_url)
        
        # Get current index.html SHA if it exists (needed for updates)
        sha = None
        try:
            response = requests.get(f"{api_base}/index.html?ref={branch}", headers=headers)
            if response.status_code == 200:
                sha = response.json()['sha']
        except:
            pass  # File doesn't exist yet
        
        # Upload/update index.html
        index_data = {
            "message": "Update tofUI batch index",
            "content": base64.b64encode(index_html.encode('utf-8')).decode('ascii'),
            "branch": branch
        }
        
        if sha:
            index_data['sha'] = sha
        
        response = requests.put(f"{api_base}/index.html", 
                                headers=headers, 
                                data=json.dumps(index_data))
        response.raise_for_status()
        
        print(f"📋 Updated index page (showing {len(batch_folders)} batches)")
        
    except Exception as e:
        print(f"⚠️  Warning: Could not update index page: {e}")


def generate_index_html(batch_folders: list, owner: str, repo: str, headers: dict, branch: str, api_base_url: str) -> str:
    """Generate the main index.html page content"""
    import requests
    from datetime import datetime
    
    # Get build details for each batch
    batch_details = []
    api_base = f"{api_base_url}/repos/{owner}/{repo}/contents"

    for batch_folder in batch_folders:
        try:
            response = requests.get(f"{api_base}/{batch_folder}?ref={branch}", headers=headers)
            if response.status_code == 200:
                builds = []
                for item in response.json():
                    if item['type'] == 'dir':
                        builds.append(item['name'])
                
                batch_details.append({
                    'name': batch_folder,
                    'builds': sorted(builds),
                    'build_count': len(builds)
                })
        except:
            continue  # Skip batches we can't read
    
    # Generate HTML using the same styling as the reports
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Terraform Reports - {repo}</title>
    <style>
        * {{
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            margin: 0;
            padding: 0;
            background-color: #f8f9fa;
            color: #333;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            min-height: 100vh;
        }}
        
        .header {{
            background: linear-gradient(135deg, #6b7280 0%, #4b5563 100%);
            color: white;
            padding: 2rem;
            text-align: center;
        }}
        
        .header h1 {{
            margin: 0;
            font-size: 2.5rem;
            font-weight: 300;
        }}
        
        .subtitle {{
            opacity: 0.9;
            font-size: 1.1rem;
            margin-top: 0.5rem;
        }}
        
        .batch-list {{
            padding: 2rem;
        }}
        
        .batch-item {{
            margin-bottom: 1.5rem;
            border: 1px solid #e9ecef;
            border-radius: 8px;
            overflow: hidden;
        }}
        
        .batch-header {{
            background: #f8f9fa;
            padding: 1rem;
            border-bottom: 1px solid #e9ecef;
            display: flex;
            justify-content: space-between;
            align-items: center;
            cursor: pointer;
            user-select: none;
        }}
        
        .batch-header:hover {{
            background: #e9ecef;
        }}
        
        .batch-name {{
            font-size: 1.2rem;
            font-weight: 500;
            color: #495057;
        }}
        
        .batch-summary {{
            color: #6c757d;
            font-size: 0.9rem;
        }}
        
        .toggle-indicator {{
            transition: transform 0.2s;
            color: #6c757d;
        }}
        
        .batch-item.collapsed .toggle-indicator {{
            transform: rotate(-90deg);
        }}
        
        .batch-builds {{
            padding: 1rem;
            background: white;
        }}
        
        .batch-item.collapsed .batch-builds {{
            display: none;
        }}
        
        .build-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
            gap: 1rem;
        }}
        
        .build-card {{
            border: 1px solid #dee2e6;
            border-radius: 4px;
            padding: 1rem;
            text-decoration: none;
            color: inherit;
            transition: box-shadow 0.2s, transform 0.2s;
        }}
        
        .build-card:hover {{
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            transform: translateY(-1px);
            text-decoration: none;
            color: inherit;
        }}
        
        .build-title {{
            font-weight: 500;
            margin-bottom: 0.5rem;
            color: #495057;
        }}
        
        .build-link {{
            color: #007bff;
            font-size: 0.9rem;
        }}
        
        .footer {{
            background: #f8f9fa;
            padding: 1.5rem 2rem;
            color: #6c757d;
            text-align: center;
            border-top: 1px solid #e9ecef;
        }}
        
        .empty-state {{
            text-align: center;
            color: #6c757d;
            padding: 3rem;
        }}
        
        @media (max-width: 768px) {{
            .header h1 {{
                font-size: 2rem;
            }}
            
            .batch-list {{
                padding: 1rem;
            }}
            
            .build-grid {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Terraform Reports</h1>
            <div class="subtitle">{owner}/{repo} • Generated {datetime.now().strftime('%Y-%m-%d %H:%M UTC')}</div>
        </div>
        
        <div class="batch-list">"""

    if not batch_details:
        html_content += """
            <div class="empty-state">
                <h3>No batches found</h3>
                <p>Upload your first terraform report to get started!</p>
            </div>"""
    else:
        for batch in batch_details:
            html_content += f"""
            <div class="batch-item collapsed">
                <div class="batch-header" onclick="toggleBatch(this)">
                    <div>
                        <div class="batch-name">{batch['name']}</div>
                        <div class="batch-summary">{batch['build_count']} builds</div>
                    </div>
                    <span class="toggle-indicator">▼</span>
                </div>
                <div class="batch-builds">
                    <div class="build-grid">"""
            
            for build in batch['builds']:
                html_content += f"""
                        <a href="{batch['name']}/{build}/report.html" class="build-card" target="_blank">
                            <div class="build-title">{build}</div>
                            <div class="build-link">View Report →</div>
                        </a>"""
            
            html_content += """
                    </div>
                </div>
            </div>"""

    html_content += f"""
        </div>
        
        <div class="footer">
            Generated by <strong>tofUI</strong> • Better OpenTofu & Terraform Plans
        </div>
    </div>
    
    <script>
        function toggleBatch(header) {{
            const batchItem = header.closest('.batch-item');
            batchItem.classList.toggle('collapsed');
        }}
        
        // Initially expand the first batch
        document.addEventListener('DOMContentLoaded', function() {{
            const firstBatch = document.querySelector('.batch-item');
            if (firstBatch) {{
                firstBatch.classList.remove('collapsed');
            }}
        }});
    </script>
</body>
</html>"""

    return html_content


if __name__ == "__main__":
    sys.exit(main())
