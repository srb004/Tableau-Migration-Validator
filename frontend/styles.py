"""Custom CSS for the validation UI - soft white + light blue, demo-ready."""

CSS = """
<style>
/* ---------- Global ---------- */
.stApp {
    background: linear-gradient(135deg, #ffffff 0%, #f0f7ff 55%, #e0efff 100%);
    color: #1e293b;
}
section[data-testid="stSidebar"] {
    background: #eff6ff !important;
    border-right: 1px solid #cbd5e1;
}
section[data-testid="stSidebar"] * { color: #1e293b !important; }

#MainMenu, footer, header { visibility: hidden; }

/* ---------- Hero ---------- */
.hero {
    padding: 28px 32px;
    border-radius: 18px;
    background: linear-gradient(135deg, #ffffff 0%, #dbeafe 100%);
    border: 1px solid #bfdbfe;
    margin-bottom: 22px;
    box-shadow: 0 8px 30px -10px rgba(59, 130, 246, 0.25);
}
.hero h1 {
    font-size: 30px;
    margin: 0 0 6px 0;
    font-weight: 700;
    letter-spacing: -0.02em;
    background: linear-gradient(90deg, #1e3a8a, #3b82f6);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.hero p { margin: 0; color: #475569; font-size: 14px; }

/* ---------- KPI cards ---------- */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 14px;
    margin: 8px 0 22px 0;
}
.kpi-card {
    background: #ffffff;
    border: 1px solid #dbeafe;
    border-radius: 14px;
    padding: 18px 20px;
    transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease;
    box-shadow: 0 2px 8px -2px rgba(59, 130, 246, 0.08);
}
.kpi-card:hover {
    transform: translateY(-2px);
    border-color: #3b82f6;
    box-shadow: 0 6px 20px -6px rgba(59, 130, 246, 0.25);
}
.kpi-label {
    font-size: 11px; color: #64748b;
    text-transform: uppercase; letter-spacing: 0.12em; margin-bottom: 8px;
}
.kpi-value { font-size: 28px; font-weight: 700; color: #1e293b; line-height: 1; }
.kpi-sub { font-size: 12px; color: #64748b; margin-top: 6px; }

.score-pill {
    display: inline-block; padding: 4px 12px; border-radius: 999px;
    font-size: 12px; font-weight: 600; letter-spacing: 0.04em;
}
.score-excellent { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
.score-good      { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; }
.score-fair      { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }
.score-poor      { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }

/* ---------- Section cards ---------- */
.section-card {
    background: #ffffff;
    border: 1px solid #e0efff;
    border-radius: 14px;
    padding: 20px 22px;
    margin-bottom: 18px;
    box-shadow: 0 2px 8px -2px rgba(59, 130, 246, 0.06);
}
.section-title {
    font-size: 14px; text-transform: uppercase; letter-spacing: 0.14em;
    color: #1e40af; margin: 0 0 12px 0;
    display: flex; align-items: center; gap: 8px; font-weight: 600;
}
.section-title::before {
    content: ""; width: 4px; height: 16px;
    background: linear-gradient(180deg, #3b82f6, #60a5fa);
    border-radius: 2px;
}

/* ---------- Source panes ---------- */
.source-pane {
    background: #ffffff; border: 1px solid #dbeafe;
    border-radius: 14px; padding: 16px 18px; margin-bottom: 16px;
    box-shadow: 0 2px 8px -2px rgba(59, 130, 246, 0.06);
}
.source-pane h4 {
    margin: 0 0 10px 0; font-size: 13px;
    text-transform: uppercase; letter-spacing: 0.1em;
    color: #1e40af; font-weight: 600;
}

/* ---------- Findings ---------- */
.finding {
    display: flex; align-items: flex-start; gap: 10px;
    padding: 12px 14px; border-radius: 10px; margin-bottom: 8px;
    background: #f8fafc; border-left: 3px solid #3b82f6;
    font-size: 14px; line-height: 1.5; color: #334155;
}
.finding.critical { border-left-color: #ef4444; background: #fef2f2; }
.finding.warning  { border-left-color: #f59e0b; background: #fffbeb; }
.finding.success  { border-left-color: #10b981; background: #f0fdf4; }
.finding-badge {
    font-size: 10px; font-weight: 700;
    padding: 2px 8px; border-radius: 4px;
    text-transform: uppercase; letter-spacing: 0.08em;
    flex-shrink: 0; margin-top: 2px;
}
.badge-critical { background: #ef4444; color: #ffffff; }
.badge-warning  { background: #f59e0b; color: #ffffff; }
.badge-success  { background: #10b981; color: #ffffff; }

/* ---------- Uploader dropzone ---------- */
[data-testid="stFileUploader"] {
    background: #f8fafc; border: 1px dashed #93c5fd;
    border-radius: 12px; padding: 6px;
}
[data-testid="stFileUploader"] section {
    background: transparent !important; border: none !important;
}

/* ---------- Uploaded-file chip (was dark - now light) ---------- */
[data-testid="stFileUploaderFile"],
[data-testid="stFileUploaderFile"] *,
[data-testid="stFileUploaderFileName"],
[data-testid="stFileUploaderFileData"],
[data-testid="stFileUploaderDeleteBtn"] {
    background: #f0f7ff !important;
    color: #1e293b !important;
}
[data-testid="stFileUploaderFile"] {
    border: 1px solid #bfdbfe !important;
    border-radius: 10px !important;
    padding: 6px 10px !important;
}
[data-testid="stFileUploaderFile"] svg { color: #3b82f6 !important; fill: #3b82f6 !important; }
[data-testid="stFileUploaderDeleteBtn"] svg { color: #64748b !important; fill: #64748b !important; }

/* ---------- Inputs ---------- */
.stTextInput input, .stSelectbox > div > div {
    background: #ffffff !important;
    color: #1e293b !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 8px !important;
}
.stTextInput input:focus { border-color: #3b82f6 !important; }

/* ---------- Buttons ---------- */
.stButton > button {
    background: linear-gradient(135deg, #3b82f6, #60a5fa);
    color: #ffffff; border: none; border-radius: 10px;
    padding: 10px 20px; font-weight: 600; letter-spacing: 0.02em;
    transition: transform .12s ease, box-shadow .12s ease;
    box-shadow: 0 4px 14px -4px rgba(59, 130, 246, 0.5);
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 20px -4px rgba(59, 130, 246, 0.7);
    background: linear-gradient(135deg, #2563eb, #3b82f6);
}
.stButton > button:disabled { opacity: 0.5; box-shadow: none; }

/* ---------- Tabs ---------- */
button[data-baseweb="tab"] {
    background: transparent !important; color: #64748b !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #1e40af !important; border-bottom-color: #3b82f6 !important;
}

/* ---------- Markdown ---------- */
.stMarkdown, .stMarkdown p { color: #334155; }
.stMarkdown code {
    background: #dbeafe; color: #1e40af;
    padding: 2px 6px; border-radius: 4px; font-size: 0.9em;
}
.stMarkdown h1, .stMarkdown h2, .stMarkdown h3 { color: #1e293b; }

/* ---------- Code blocks (session id was dark - now light) ---------- */
[data-testid="stCodeBlock"],
[data-testid="stCodeBlock"] pre,
[data-testid="stCodeBlock"] code,
section[data-testid="stSidebar"] [data-testid="stCodeBlock"],
section[data-testid="stSidebar"] [data-testid="stCodeBlock"] pre,
section[data-testid="stSidebar"] [data-testid="stCodeBlock"] code {
    background: #f8fafc !important;
    color: #1e40af !important;
    border: 1px solid #dbeafe !important;
    border-radius: 8px !important;
}
pre, pre code { background: #f8fafc !important; color: #1e40af !important; }

/* ---------- History rows ---------- */
.history-row {
    display: grid;
    grid-template-columns: 1.4fr 1fr 1fr 0.8fr 0.8fr;
    gap: 12px; padding: 10px 14px; border-radius: 8px;
    background: #ffffff; border: 1px solid #e0efff;
    margin-bottom: 6px; font-size: 13px;
    align-items: center; color: #334155;
}
.history-row.header {
    background: transparent; border: none; color: #64748b;
    text-transform: uppercase; font-size: 10px; letter-spacing: 0.12em;
}
.status-success { color: #059669; font-weight: 600; }
.status-failed  { color: #dc2626; font-weight: 600; }

/* ---------- Radio + captions ---------- */
.stRadio > div { background: transparent !important; }
.stRadio label { color: #334155 !important; }
.stCaption, [data-testid="stCaptionContainer"] { color: #64748b !important; }

/* ---------- Alerts ---------- */
.stAlert { border-radius: 10px; }

/* ---------- Expander ---------- */
[data-testid="stExpander"] {
    background: #ffffff; border: 1px solid #dbeafe; border-radius: 10px;
}

/* ---------- Progress bar (light theme) ---------- */
[data-testid="stProgressBar"] > div > div {
    background: linear-gradient(90deg, #3b82f6, #60a5fa) !important;
}
[data-testid="stProgress"] > div { background: #e0efff !important; }
</style>
"""
