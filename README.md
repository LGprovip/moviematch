# MovieMatch Studio

Ứng dụng web gợi ý phim xây dựng bằng **FastAPI**, **SQLAlchemy**, **PostgreSQL** và **Jinja2**, sử dụng tập dữ liệu **MovieLens** (9.742 phim) với thuật toán **Adjusted Cosine** kết hợp **Significance Weighting**, **Bayesian Weighted Rating**, **Cold-Start Fallback** và hệ thống tài khoản / Tủ phim cá nhân.

## Tính năng chính

- **Khám phá & lọc danh mục (`/`)**: Tìm kiếm trực tiếp (hỗ trợ tên đảo mạo từ như `The Matrix` / `Matrix, The`), lọc theo thể loại, thập kỷ (bao gồm phim kinh điển `< 1980`), sắp xếp theo **Phổ biến nhất**, **Điểm cao nhất** (Bayesian Weighted Rating với ngưỡng tối thiểu 20 lượt đánh giá) và **Mới nhất trước**, phân trang máy chủ.
- **Chi tiết & Mạng gợi ý (`/recommendations/{movie_id}`)**: Hiển thị thông tin phim, KPI, tab danh sách thẻ, bản đồ mạng tương đồng (`networkCanvas`), modal so sánh DNA phim và lưu/xóa Tủ phim.
- **Cold-Start Fallback**: Khi phim có quá ít lượt đánh giá chung để tạo gợi ý cộng tác, hệ thống tự động chuyển sang đề xuất các phim cùng thể loại nổi bật theo **Bayesian Weighted Rating** kèm banner giải thích.
- **Trộn gu AI (`/blend`) & Thống kê (`/stats`)**: Kết hợp nhiều phim yêu thích để khám phá gợi ý và xem tổng quan dataset.
- **Xác thực & Tủ phim cá nhân (`/login`, `/register`, `/favorites`)**: Quản lý phiên đăng nhập bằng `SessionMiddleware`, `pwdlib`, `itsdangerous` và lưu trữ danh sách phim yêu thích trên PostgreSQL.
- **REST API**:
  - `GET /api/movies` — Tìm kiếm nhanh theo từ khóa.
  - `GET /api/movies/explore` — Lọc, sắp xếp và phân trang danh mục phim.
  - `GET /api/movies/{movie_id}/similar` — Lấy phim tương tự (kèm cờ `is_fallback`).
  - `GET /health` — Kiểm tra trạng thái ứng dụng và kết nối cơ sở dữ liệu.

## Cấu trúc dự án

```text
moviematch/
├── app/
│   ├── auth.py
│   ├── database.py
│   ├── main.py
│   ├── queries.py
│   ├── security.py
│   ├── static/
│   └── templates/
│       ├── base.html
│       ├── index.html
│       ├── recommendations.html
│       ├── blend.html
│       ├── stats.html
│       └── favorites.html
├── requirements.txt
└── README.md