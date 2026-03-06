"""Basic usage of the Gap Analysis Tool."""

from gap_analysis_tool.core import parse_spec_requirements, analyze_gaps, generate_remediation_plan, format_report, GapAnalysisReport
from datetime import datetime, timezone

# Sample specification
spec_content = """
# Admin Panel Requirements

## Authentication
- **Login**: Users can log in with email and password
- **Logout**: Users can log out and session is cleared
- **Session persistence**: Session survives page refresh

## CRUD Operations
- **User management**: Admin can create, read, update, delete users
- **Post management**: Admin can manage blog posts with rich text editor
- **Category management**: Admin can organize posts into categories
- **Bulk delete**: Admin can select multiple items and delete them in a single action

## Dashboard
- **Analytics display**: Dashboard shows key metrics and charts
- **Recent activity**: Dashboard shows recent user and content activity
"""

# Sample codebase files (simulating what scan_codebase would return)
codebase_files = {
    "src/auth/login.py": "def login(email, password):\n    # authenticate user\n    session.create(user)\n    return redirect('/dashboard')\n",
    "src/auth/logout.py": "def logout():\n    session.clear()\n    return redirect('/login')\n",
    "src/admin/users.py": "class UserAdmin:\n    def create(self, data): pass\n    def read(self, id): pass\n    def update(self, id, data): pass\n    def delete(self, id): pass\n",
    "src/admin/posts.py": "class PostAdmin:\n    def create(self, data): pass\n    def list(self): pass\n",
    "src/dashboard/views.py": "def dashboard():\n    metrics = get_analytics()\n    return render('dashboard.html', metrics=metrics)\n",
}

# Parse requirements
requirements = parse_spec_requirements(spec_content, spec_name="admin-panel")
print(f"Found {len(requirements)} requirements\n")

# Analyze gaps
findings = analyze_gaps(requirements, codebase_files)
remediation = generate_remediation_plan(findings)

# Build report
report = GapAnalysisReport(
    spec_name="admin-panel",
    findings=tuple(findings),
    remediation_plan=tuple(remediation),
    generated_at=datetime.now(timezone.utc).isoformat(),
    codebase_path="./src",
)

print(format_report(report))
