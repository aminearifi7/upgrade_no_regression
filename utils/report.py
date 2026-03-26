from datetime import datetime
from utils.logger import Logger

class Report:
    """Collects and generates the final execution report."""
    
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Report, cls).__new__(cls)
            cls._instance.results = []
            cls._instance.logger = Logger().get_logger()
        return cls._instance

    def ok_webui(self, step_name):
        """Logs a successful WebUI step."""
        self.results.append({"step": step_name, "status": "OK_WEBUI", "details": "Applied via WebUI"})
        self.logger.info(f"[REPORT] {step_name} -> OK_WEBUI")

    def ok_dm(self, step_name, details=""):
        """Logs a successful DM (fallback) step."""
        self.results.append({"step": step_name, "status": "OK_DM", "details": f"Fallback: {details}"})
        self.logger.info(f"[REPORT] {step_name} -> OK_DM ({details})")

    def skipped(self, step_name, reason=""):
        """Logs a skipped step."""
        self.results.append({"step": step_name, "status": "SKIPPED", "details": reason})
        self.logger.warning(f"[REPORT] {step_name} -> SKIPPED ({reason})")

    def failed(self, step_name, error=""):
        """Logs a failed step."""
        self.results.append({"step": step_name, "status": "FAILED", "details": error})
        self.logger.error(f"[REPORT] {step_name} -> FAILED ({error})")

    def generate_summary(self):
        """Returns a formatted string summary of the execution."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        report = []
        report.append("=" * 60)
        report.append(f"AUTOMATION REPORT — {timestamp}")
        report.append("=" * 60)
        
        ok_webui_count = 0
        ok_dm_count = 0
        skipped_count = 0
        failed_count = 0
        
        for res in self.results:
            status_tag = f"[{res['status']}]".ljust(12)
            report.append(f"{status_tag} {res['step'].ljust(30)} -> {res['details']}")
            
            if res['status'] == "OK_WEBUI": ok_webui_count += 1
            elif res['status'] == "OK_DM": ok_dm_count += 1
            elif res['status'] == "SKIPPED": skipped_count += 1
            elif res['status'] == "FAILED": failed_count += 1
            
        report.append("=" * 60)
        report.append(f"Total: {ok_webui_count} OK | {ok_dm_count} fallback DM | {skipped_count} skipped | {failed_count} failed")
        report.append("=" * 60)
        
        return "\n".join(report)

    def print_report(self):
        """Prints the summary report to the log."""
        summary = self.generate_summary()
        for line in summary.split("\n"):
            self.logger.info(line)
