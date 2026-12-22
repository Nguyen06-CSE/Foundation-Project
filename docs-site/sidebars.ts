import type { SidebarsConfig } from '@docusaurus/plugin-content-docs';

/** Navigation follows the reader journey and lists every Markdown document once. */
const sidebars: SidebarsConfig = {
  guidesSidebar: [
    { type: 'doc', id: 'README', label: 'Cổng tài liệu Foundation Project' },
    { type: 'category', label: 'Bắt đầu: hiểu sản phẩm', collapsed: false, items: [
      'co-che-cot-loi/README', 'co-che-cot-loi/bao-ve', 'co-che-cot-loi/minh-chung',
      'tong-quan/README', 'tong-quan/boi-canh-va-muc-tieu', 'tong-quan/pham-vi-san-pham', 'tong-quan/thuat-ngu',
    ] },
    { type: 'category', label: 'Chạy hệ thống trên máy local', collapsed: false, items: [
      'huong-dan-local/README', 'huong-dan-local/cai-dat-moi-truong', 'huong-dan-local/khoi-chay-he-thong',
      'huong-dan-local/cau-hinh-va-bien-moi-truong', 'huong-dan-local/xu-ly-su-co-local',
    ] },
  ],

  featuresSidebar: [
    { type: 'doc', id: 'tinh-nang/README', label: 'Bản đồ tính năng' },
    { type: 'category', label: 'Hành trình người dùng', collapsed: false, items: [
      'tinh-nang/kho-ca-nhan-va-quan-ly-tai-lieu', 'tinh-nang/kho-nhom-va-khong-gian-lam-viec',
      'tinh-nang/kho-hoc-lieu-va-duyet-tai-lieu', 'tinh-nang/tim-kiem-va-tra-cuu',
      'tinh-nang/xem-truoc-va-xu-ly-noi-dung', 'tinh-nang/chia-se-va-lien-ket-tai-lieu',
      'tinh-nang/toi-uu-loc-tai-lieu-va-loading', 'tinh-nang/thung-rac-va-giai-tan-nhom',
      'tinh-nang/tra-cuu-ho-tro-AI-va-goi-y-noi-dung', 'tinh-nang/nhat-ky-hoat-dong-va-thong-ke',
    ] },
    { type: 'category', label: 'Yêu cầu theo use case', collapsed: true, items: [
      'requirements/use-cases/README', 'requirements/use-cases/UC01_UPLOAD_AND_DEDUPLICATION',
      'requirements/use-cases/UC02_COMMUNITY_SUBMISSION_AND_APPROVAL', 'requirements/use-cases/UC03_DOCUMENT_FORKING_AND_SHARING',
      'requirements/use-cases/UC04_FULLTEXT_SEARCH_AND_PREVIEW', 'requirements/use-cases/UC05_TRASH_LIFECYCLE_AND_PURGE',
      'requirements/use-cases/UC06_GROUP_WORKSPACE_COLLABORATION', 'requirements/use-cases/UC07_AI_ASSISTED_RETRIEVAL_AND_INSIGHTS',
    ] },
  ],

  apiDataSidebar: [
    { type: 'category', label: 'Thiết kế hệ thống', collapsed: false, items: [
      'kien-truc/README', 'kien-truc/tong-quan-kien-truc', 'kien-truc/quy-trinh-hoat-dong-he-thong',
      'kien-truc/backend-fastapi', 'kien-truc/frontend-react', 'kien-truc/he-thong-luu-tru-tap-tin',
      'kien-truc/bao-mat-va-phan-quyen', 'kien-truc/ai-vector-va-rag-co-ban',
      { type: 'category', label: 'Architecture Decision Records', collapsed: true, items: [
        'kien-truc/quyet-dinh-kien-truc/ADR-001-LOCAL-STORAGE-ARCHITECTURE', 'kien-truc/quyet-dinh-kien-truc/ADR-002-DOCUMENT-CLONING-FORKING',
        'kien-truc/quyet-dinh-kien-truc/ADR-003-POSTGRESQL-FULLTEXT-SEARCH', 'kien-truc/quyet-dinh-kien-truc/ADR-004-CLIENT-SIDE-DOCUMENT-PREVIEW',
        'kien-truc/quyet-dinh-kien-truc/ADR-005-SHA256-DEDUPLICATION', 'kien-truc/quyet-dinh-kien-truc/ADR-006-POSTGRESQL-HYBRID-RAG-PGVECTOR',
      ] },
    ] },
    { type: 'category', label: 'Dữ liệu và PostgreSQL', collapsed: false, items: [
      'co-so-du-lieu/README', 'co-so-du-lieu/mo-hinh-thuc-the-erd', 'co-so-du-lieu/tu-dien-du-lieu', 'co-so-du-lieu/db-schema-map',
      'co-so-du-lieu/alembic-va-tien-hoa-schema', 'co-so-du-lieu/postgresql-chuyen-sau', 'co-so-du-lieu/phan-chia-backend-postgresql',
      'co-so-du-lieu/phien-ban-tai-lieu', 'co-so-du-lieu/xoa-va-giai-tan', 'co-so-du-lieu/ban-giao-noi-dung-xoa-va-giai-tan',
      'co-so-du-lieu/ban-giao-phien-ban-va-pa3', 'co-so-du-lieu/kiem-thu-pa3-xoa-tai-lieu', 'co-so-du-lieu/thong-ke-va-tuong-tac',
      'co-so-du-lieu/thu-nghiem-thong-ke', 'co-so-du-lieu/de-cuong-slide-xoa-va-giai-tan', 'co-so-du-lieu/BAO_CAO_KET_QUA_THUC_THI_MUC_4',
      'co-so-du-lieu/BAO_CAO_RA_SOAT_VA_TOI_UU_CSDL',
    ] },
    { type: 'category', label: 'REST API', collapsed: false, items: [
      'api/README', 'api/API_CONVENTIONS', 'api/AUTHENTICATION', 'api/ERROR_HANDLING', 'api/API_CATALOG',
    ] },
  ],

  opsSidebar: [
    { type: 'category', label: 'Kiểm thử và giới hạn hiện tại', collapsed: false, items: [
      'kiem-thu-va-han-che/README', 'kiem-thu-va-han-che/ke-hoach-dong-bo-docs', 'kiem-thu-va-han-che/chien-luoc-va-ke-hoach-kiem-thu',
      'kiem-thu-va-han-che/kich-ban-kiem-thu', 'kiem-thu-va-han-che/ai-baseline', 'kiem-thu-va-han-che/kiem-thu-ai-vector-va-ket-qua-nghiem-thu',
      'kiem-thu-va-han-che/hien-trang-va-gioi-han-he-thong',
    ] },
    { type: 'category', label: 'Yêu cầu nghiệp vụ', collapsed: true, items: [
      'requirements/README', 'requirements/BUSINESS_REQUIREMENTS', 'requirements/FUNCTIONAL_REQUIREMENTS', 'requirements/NON_FUNCTIONAL_REQUIREMENTS', 'requirements/BUSINESS_RULES',
    ] },
    { type: 'category', label: 'Mẫu kiểm thử và xác minh local', collapsed: true, items: [
      'luu-tru/test-case/README', 'luu-tru/test-case/huong-dan-test-thu-cong-phase-06A', 'luu-tru/test-case/phase-06A-06B-local-db-verification',
      'luu-tru/test-case/file-upload/phase-03-mau-kiem-thu', 'luu-tru/test-case/file-upload/rag-question-regression',
      'luu-tru/test-case/truong-hop-thu-va-ket-qua/phase-03-kiem-thu-thuc-te', 'luu-tru/test-case/bao-cao-test-thu-cong-phase-06A-sv-an/report',
    ] },
  ],

  pmSidebar: [
    { type: 'category', label: 'Quy chuẩn và biểu mẫu', collapsed: false, items: [
      'tinh-nang/template-tai-lieu-tinh-nang', 'templates/ADR_TEMPLATE', 'templates/FEATURE_TEMPLATE', 'templates/TEST_CASE_TEMPLATE',
    ] },
    { type: 'category', label: 'Kế hoạch AI và CSDL', collapsed: true, items: [
      'luu-tru/ke-hoach/AI-Vector/README', 'luu-tru/ke-hoach/AI-Vector/dinh-huong-hoi-dap-hai-tang-va-nhan-dien-cau-hoi',
      'luu-tru/ke-hoach/AI-Vector/huong-dan-van-hanh-AI-vector', 'luu-tru/ke-hoach/AI-Vector/ke-hoach-AI-cai-tien', 'luu-tru/ke-hoach/AI-Vector/ke-hoach-AI-chi-tiet',
      'luu-tru/ke-hoach/AI-Vector/ke-hoach-opencode-preview-va-tom-tat', 'luu-tru/ke-hoach/AI-Vector/ke-hoach-trien-khai-AI', 'luu-tru/ke-hoach/AI-Vector/ke-hoach-vuot-block',
      'luu-tru/ke-hoach/AI-Vector/nhat-ky-loi-va-ban-sua-AI-vector', 'luu-tru/ke-hoach/AI-Vector/yeu-cau-preview-va-tom-tat-tai-lieu',
      'luu-tru/ke-hoach/CSDL/DB_AUDIT_REMEDIATION', 'luu-tru/ke-hoach/CSDL/DB_SCHEMA_MAP',
    ] },
    { type: 'category', label: 'Kho lưu trữ lịch sử', collapsed: true, items: [
      'luu-tru/README', 'luu-tru/huong-dan-local-db-neon-docker',
      { type: 'category', label: 'Triển khai cloud cũ', collapsed: true, items: [
        'luu-tru/deployment-cu/README', 'luu-tru/deployment-cu/DEPLOYMENT_GUIDE', 'luu-tru/deployment-cu/ENVIRONMENT_CONFIGURATION', 'luu-tru/deployment-cu/ENV_VARIABLES',
        'luu-tru/deployment-cu/STORAGE_R2', 'luu-tru/deployment-cu/RELEASE_AND_ROLLBACK', 'luu-tru/deployment-cu/TROUBLESHOOTING', 'luu-tru/deployment-cu/BUG_FIX_REPORT',
      ] },
      { type: 'category', label: 'Báo cáo và bàn giao', collapsed: true, items: [
        'luu-tru/bao-cao/README', 'luu-tru/bao-cao/PROJECT_STATUS_REPORT', 'luu-tru/bao-cao/AUDIT_REPORT', 'luu-tru/bao-cao/ACTIVITY_TRACKING',
        'luu-tru/bao-cao/bao-cao-ui-tom-tat-markdown-va-tien-do-ai', 'luu-tru/bao-cao/ke-hoach-ui-tom-tat-markdown-va-tien-do-ai', 'luu-tru/bao-cao/report/10-05-2026-Nguyen',
        'luu-tru/bao-cao/report-codex/ai-insights-backend-review', 'luu-tru/bao-cao/report-codex/bao-cao-cai-thien-rag-va-goi-y-cau-hoi', 'luu-tru/bao-cao/report-codex/bao-cao-test-thuc-te-rag-document-1260',
        'luu-tru/bao-cao/report-codex/document-card-processing-progress', 'luu-tru/bao-cao/report-codex/document-insights-ui-feedback', 'luu-tru/bao-cao/report-codex/opencode-phase03-final-ui-review-result',
        'luu-tru/bao-cao/report-codex/opencode-phase03-final-ui-review', 'luu-tru/bao-cao/report-codex/opencode-phase03-followup-result', 'luu-tru/bao-cao/report-codex/opencode-phase03-followup-task',
        'luu-tru/bao-cao/report-codex/opencode-phase03-manual-feedback', 'luu-tru/bao-cao/report-codex/opencode-preview-va-tom-tat-result', 'luu-tru/bao-cao/report-codex/phase-00-du-lieu-mau-va-duong-co-so',
        'luu-tru/bao-cao/report-codex/phase-01-hop-nhat-noi-dung-va-lap-chi-muc-doan', 'luu-tru/bao-cao/report-codex/phase-02-embedding-va-tim-kiem-ket-hop', 'luu-tru/bao-cao/report-codex/phase-03-hoi-dap-tom-tat-trich-dan',
        'luu-tru/bao-cao/report-codex/phase-03-review-manual-feedback', 'luu-tru/bao-cao/report-codex/phase-04-goi-y-tag-va-tai-lieu-lien-quan', 'luu-tru/bao-cao/report-codex/phase-05-review-by-agent',
        'luu-tru/bao-cao/report-codex/phase-05-thong-ke-chu-de-quan-tam', 'luu-tru/bao-cao/report-codex/phase-06-codex-review-va-khac-phuc', 'luu-tru/bao-cao/report-codex/phase-06-tong-ket-nghiem-thu-va-ban-giao',
        'luu-tru/bao-cao/report-codex/phase-06A-fix-indexing-va-hoi-quy', 'luu-tru/bao-cao/report-codex/phase-06A-hoi-quy-va-nghiem-thu', 'luu-tru/bao-cao/report-codex/phase-06B-tai-lieu-hoa-va-ban-giao',
        'luu-tru/bao-cao/report-codex/phase-06C-dong-bo-tai-lieu-chinh-thuc', 'luu-tru/bao-cao/report-codex/phase-06D-insights-benchmark-local', 'luu-tru/bao-cao/report-codex/phase-06D-nghiem-thu-postgresql-local',
        'luu-tru/bao-cao/report-codex/phase-06D-permission-matrix-local', 'luu-tru/bao-cao/report-codex/phase-06D-upload-integration-local', 'luu-tru/bao-cao/report-codex/tai-cau-truc-tai-lieu-01-06',
        'luu-tru/bao-cao/report-codex/phase-06A-artifacts/hybrid_benchmark',
      ] },
      { type: 'category', label: 'Tài liệu cũ và phân rã công việc', collapsed: true, items: [
        'luu-tru/tai-lieu-du-an-cu/MoTaDuAn', 'luu-tru/tai-lieu-du-an-cu/roadmap', 'luu-tru/tai-lieu-du-an-cu/backlog', 'luu-tru/tai-lieu-du-an-cu/mau-slide-thuyet-trinh', 'luu-tru/tai-lieu-du-an-cu/DOCUMENTATION_GUIDE',
        'luu-tru/phan-ra-cong-viec/PhanRaChucNang', 'luu-tru/phan-ra-cong-viec/BoSung-PhanRaChucNang', 'luu-tru/minh-chung-tai-nguyen-su-dung/minh-chung-truy-van-log-thay-vi-cot-moi',
      ] },
    ] },
  ],
};

export default sidebars;
