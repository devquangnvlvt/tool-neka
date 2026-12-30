# RuleCode.md — Tài liệu Chi tiết Hệ thống & Chức năng Dự án Tool Neka

> Tài liệu này tổng hợp toàn bộ kiến trúc, cấu trúc dữ liệu, API Backend, công cụ CLI, chức năng Frontend và các quy tắc lập trình đang có trong dự án **Tool Neka**.

---

## 1. Tổng quan Dự án

**Tool Neka** là một ứng dụng web + bộ công cụ Python chạy local (qua HTTP server tích hợp) dùng để:
1. **Tải dữ liệu Kit từ Neka.cc** (giải nén metadata, tải ảnh gốc, áp dụng bảng màu gradient LUT, tổ chức thư mục theo cấu trúc layer chuẩn).
2. **Quản lý, chỉnh sửa, kiểm duyệt và lắp ghép nhân vật (Character Creator)** cho các bộ kit Neka (và tương thích một phần `p_config.json` của Picrew).
3. **Xử lý hàng loạt** ảnh/layer/màu sắc/thumbnail trước khi đưa vào sử dụng hoặc đóng gói `.zip`.

### Tech Stack
- **Backend:** Python (`http.server`, `socketserver.ThreadingMixIn`, `Pillow`, `numpy`, `requests`, `selenium`, `webdriver-manager`).
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (`character-creator.html`, `js/character-creator.js`, `css/character-creator.css`, `index.html`).
- **Lưu trữ dữ liệu:** Thư mục mạng UNC hoặc local cấu hình trong `config.py`.

---

## 2. Cấu trúc File & Quy ước Dữ liệu

### 2.1. Cấu trúc mã nguồn trong Workspace
| File / Thư mục | Vai trò |
| :--- | :--- |
| `app_server.py` | Web server chính (cổng `8000`), cung cấp toàn bộ API REST (`/api/*`) và proxy file tĩnh (`/downloads/*`). |
| `config.py` | Cấu hình đường dẫn gốc `DATA_DIR` (`\\MR-NQC155\Data Art Test`) và thùng rác `TRASH_DIR` (`\\MR-NQC155\Data Art Test\thung_rac`). Tự động tạo thư mục nếu chưa có. |
| `folder.json` | Danh sách thư mục danh mục cha trong `DATA_DIR` (hiện tại: `["thuong", "tram", "ly", "quyen"]`). |
| `character-creator.html` | Giao diện chính của trình tạo & quản lý nhân vật (TRÂM CMC - Local). |
| `js/character-creator.js` | Toàn bộ logic frontend (~5379 dòng): render canvas, gọi API, phím tắt, modal ghép layer, crop thumb, debug file, fix màu... |
| `css/character-creator.css` | Giao diện styling cho `character-creator.html`. |
| `index.html` | Giao diện web đơn giản để nhập ID Neka, tải kit mới và theo dõi tiến trình tải về dạng `.zip`. |
| `download_neka_kit.py` | Script tải kit từ `neka.cc/composer/<ID>` bằng Selenium + giải nén base62 + áp gradient màu. |
| `delete_neka_part.py` | Module/CLI xóa một bộ phận (part) theo chỉ số `Y` và tự động đánh lại chỉ số `X`, `Y` cho các thư mục còn lại. |
| `zip_neka_kit.py` | Module/CLI đóng gói thư mục kit thành file `<kit>.zip` trong `DATA_DIR`. |
| `generate_kits_list.py` | Script CLI quét `folder.json` và `DATA_DIR` để xuất file `kits.json` (hiện tại `app_server.py` đã quét động qua `/api/get_kits_list`). |
| `check_missing_thumbnails.py` | Script CLI kiểm tra các thư mục thiếu `thumb_*.png` và lưu báo cáo `missing_thumbnails_report.json`. |
| `image_check.py` | Module kiểm tra ảnh lỗi và thống kê đuôi ảnh của kit, đọc file song song. Dùng bởi `/api/check_corrupted_images`. |
| `requirements.txt` | Danh sách thư viện Python cần thiết (`selenium`, `webdriver-manager`, `requests`, `Pillow`, `numpy`). |

### 2.2. Cấu trúc dữ liệu một Kit trong `DATA_DIR`
Mỗi kit là một thư mục (ví dụ `neka_13819` hoặc nằm trong thư mục cha như `tram/ten_kit_12345`), bên trong gồm:
- `metadata.json`: Dữ liệu gốc giải nén từ `window.__NEXT_DATA__` của Neka (chứa `parts`, `tonings`, `layerHeights`, `crop`, `addonTextures`, v.v.).
- `p_config.json` *(tùy chọn, nếu là kit Picrew)*: Chứa kích thước canvas (`w`, `h`) và `pList`.
- `separated_layers.json`: Danh sách tên các thư mục bộ phận có nhiều layer tách rời (multi-layer).
- `cache_blobs/` *(nằm ở cấp cha của kit)*: Lưu cache ảnh blob gốc tải từ `https://img2.neka.cc/<blob>` để tái sử dụng khi áp nhiều màu.
- **Thư mục bộ phận (`X-Y` hoặc `X-Y-Z`)**:
  - `X`: Thứ tự vẽ / độ cao layer (dùng để sắp xếp chồng layer trên Canvas: `X` nhỏ vẽ trước, `X` lớn vẽ sau).
  - `Y`: Chỉ số thứ tự bộ phận gốc (1-based index, khớp với vị trí trong `metadata.json` -> `data.parts[Y-1]`).
  - `Z` *(tùy chọn)*: Nhãn phụ hoặc tên bộ phận (ví dụ `100-51-test`).
  - Bên trong thư mục bộ phận chứa:
    - `nav.png` / `nav.webp`: Icon đại diện bộ phận trên thanh điều hướng.
    - `thumb_<N>.png` / `thumb_<N>.webp`: Ảnh thu nhỏ (200x200) của item thứ `N`.
    - `<N>.png` / `<N>.webp`: Ảnh item (nếu bộ phận không chia màu — chế độ `default`).
    - **Thư mục màu con** (ví dụ `FF0000`, `FF0000_2`, ...): Chứa các file `<N>.png` / `<N>.webp` đã áp màu tương ứng.

---

## 3. Chi tiết Backend (`app_server.py`)

Server chạy đa luồng (`ThreadedHTTPServer`) tại `http://localhost:8000`.

### 3.1. Cơ chế Bảo mật & Tiện ích cốt lõi
- `safe_join(base, *paths)`: Chuẩn hóa đường dẫn và kiểm tra chống Path Traversal (`ValueError` nếu thoát ra ngoài `base`).
- `validate_id(id_str, allow_space=False)`: Chỉ cho phép ký tự `a-zA-Z0-9_-\./`; tên bộ (kit) gọi với `allow_space=True` để nhận cả khoảng trắng.
- `sanitize_error(message)`: Thay đường dẫn tuyệt đối của project thành `[PROJECT_ROOT]` trước khi trả lỗi về client.
- `move_to_trash(path, kit_folder, part_folder)`: **Không xóa vĩnh viễn** mà di chuyển file/thư mục vào `TRASH_DIR` với tên dạng `<YYYYMMDD-HHMMSS>_<kit>_<part>_<basename>`.
- `natural_sort_key(s)`: Sắp xếp tự nhiên theo số (ví dụ `2.png` đứng trước `10.png`).
- **Headers bảo mật**: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`. Chặn directory listing trên các URL kết thúc bằng `/`.

### 3.2. Danh sách GET Endpoints
1. `GET /downloads/<rel_path>`: Proxy phục vụ file ảnh/tài nguyên trực tiếp từ `DATA_DIR` (hỗ trợ UNC path mà trình duyệt không mở trực tiếp được), có kiểm tra nằm trong `DATA_DIR` và cache 1 giờ (`max-age=3600`).
2. `GET /api/get_ip`: Trả về địa chỉ IP LAN hiện tại của máy chạy server (`get_local_ip()`).
3. `GET /api/zip_kit?kit=<kit_folder>`: Nén và trả về file `<kit_folder>.zip` để trình duyệt tải xuống.
4. `GET /api/debug_folder_files?kit=...&folder=...&color=...`: Liệt kê tất cả file trong thư mục bộ phận (và màu đang chọn, kèm `nav.png`/`thumb_*.png` từ thư mục cha nếu đang xem màu con).

### 3.3. Danh sách POST Endpoints (`/api/*`)

#### A. Quản lý Kit & Cấu trúc
- `POST /api/get_kits_list`: Quét `folder.json` (các thư mục cha trong `DATA_DIR`) và các thư mục kit nằm trực tiếp ngoài `DATA_DIR` (bỏ qua `cache_blobs`), trả về danh sách `kits` và `parents`.
- `POST /api/get_kit_structure`: Phân tích toàn bộ cấu trúc kit:
  - Đọc `separated_layers.json` và `metadata.json`.
  - Quét các thư mục `X-Y(-Z)`, đếm số item (`items_count`), kiểm tra có `nav.png`/`nav.webp` (`has_nav`), liệt kê `thumb_*` bị thiếu (`missing_thumbs`), kiểm tra ảnh thiếu (`missing_images`), khoảng trống trong từng màu (`color_gaps`), số lượng ảnh mỗi màu (`color_image_counts`), mã màu sai định dạng HEX (`invalid_colors`), trùng mã màu trong bộ phận (`duplicate_colors`), số layer mỗi item từ metadata (`item_layer_counts`).
  - Phát hiện cảnh báo: trùng giá trị `X` (`duplicates`), thiếu liên tục `missing_x`, `missing_y`.
  - Trích xuất kích thước canvas toàn cục (`canvas_width`, `canvas_height`, mặc định `1436x1902`).
- `POST /api/zip_kit`: Tạo và trả về file zip của kit.
- `POST /api/download_kit`: Gọi subprocess `python download_neka_kit.py <id> [--out <path>]`, nén thành `.zip` và trả về client.
- `POST /api/check_progress`: Đọc file tiến trình `progress_<id>.json` trong thư mục tạm hệ thống (`tempfile.gettempdir()`).

#### B. Quản lý Bộ phận (Part Folders)
- `POST /api/rename_folder`: Đổi tên thư mục bộ phận. Bắt buộc đúng định dạng `^\d+-\d+(?:-.*)?$`, kiểm tra trùng `X` với thư mục khác, đồng bộ đổi tên trong `items_merged/` và `separated_layers.json`.
- `POST /api/delete_part`: Gọi `delete_part(kit, y)` để chuyển thư mục có chỉ số `Y` vào `TRASH_DIR`, tự động giảm `X` và `Y` cho các thư mục lớn hơn và cập nhật `separated_layers.json`.
- `POST /api/reorder_parts`: Đổi tên hàng loạt thư mục bộ phận theo danh sách `renames: [{old, new}]` theo quy trình 2 bước (đổi sang `.tmp` trước để tránh xung đột khi hoán đổi vị trí A ↔ B), đồng bộ `items_merged/` và `separated_layers.json`.
- `POST /api/merge_folders`: Gộp 2 thư mục bộ phận (`folder1`, `folder2`) thành `new_folder`. Đánh số lại toàn bộ ảnh gốc và ảnh trong các thư mục màu con liên tiếp từ `1..N`, copy `nav`, chuyển 2 thư mục cũ vào thùng rác, cập nhật `separated_layers.json`.
- `POST /api/merge_multiple_folders`: Gộp >= 2 thư mục bộ phận thành `new_folder_name`. Ngoài việc gộp ảnh, copy `nav` và cập nhật `separated_layers.json`, còn:
  - Gộp mảng `items` trong `metadata.json` và nén mảng `parts`.
  - Dùng cơ chế backup tạm (`_bak_<pid>`) để rollback nếu lỗi trước khi đưa vào thùng rác.
  - Tự động tính lại tọa độ `X-Y` (relative shift) cho toàn bộ các thư mục bộ phận còn lại trong kit.

#### C. Quản lý Ảnh, File & Layer Details
- `POST /api/list_part_images`: Liệt kê ảnh (`N.png`/`N.webp`, bỏ qua `nav.*` và `thumb_*`) trong thư mục bộ phận hoặc thư mục màu con, sắp xếp theo số thứ tự, kèm tọa độ `x, y` (tự nhận diện nếu ảnh đã full canvas `1436x1902` thì `x=0, y=0`, ngược lại lấy từ `p_config.json` hoặc `metadata.json`).
- `POST /api/get_item_layers`: Đọc `metadata.json` để trả về chi tiết các layer (`main` blob và `addonTextures` blob kèm tọa độ `x, y, w, h`) của một `item_number` cụ thể.
- `POST /api/upload_file`: Nhận chuỗi Base64 và lưu thành file vào thư mục bộ phận hoặc thư mục màu con (riêng `nav.*` luôn lưu ở thư mục gốc bộ phận).
- `POST /api/rename_file`: Đổi tên một file trong cùng thư mục.
- `POST /api/delete_file`: Chuyển file vào `TRASH_DIR`.
- `POST /api/batch_delete_reorder`: Xóa danh sách các chỉ số ảnh `indices` (kèm `thumb_<idx>`) trong thư mục hiện tại hoặc **tất cả các thư mục màu** (`apply_all: true`), sau đó đánh số lại các ảnh còn lại thành `1, 2, 3...` liên tiếp.
- `POST /api/reorder_images`: Sắp xếp lại toàn bộ ảnh hợp lệ trong từng thư mục màu (hoặc root nếu không có màu) theo `natural_sort_key` và đánh số lại `1, 2, 3...` qua bước trung gian `reorder_tmp_`.

#### D. Quản lý Thumbnail & Nav
- `POST /api/create_thumb`: Tạo `thumb_<N>.png` (resize 200x200 LANCZOS) từ một file ảnh nguồn.
- `POST /api/auto_create_thumbs`: Quét toàn bộ kit (hoặc một `folder` chỉ định), lấy ảnh `N.png`/`N.webp`/`N.jpg` đầu tiên tìm thấy (ưu tiên root, rồi đến subfolder màu), chuẩn hóa về `1436x1902` rồi resize `200x200` lưu thành `thumb_<N>.png`. Thumb rỗng 0 byte được tạo lại. Ảnh không tạo được nằm trong `stats.failed` kèm lý do; kit không có thư mục `X-Y` trực tiếp thì trả lỗi và gợi ý thư mục con chứa bộ thật.
- `POST /api/delete_all_thumbs`: Xóa toàn bộ file `thumb_<N>.png/webp` trong toàn kit hoặc một `folder` chỉ định.
- `POST /api/crop_batch_thumbs`: Cắt ảnh theo vùng `(x, y, width, height)` và resize `200x200` để tạo `thumb_<N>.png` hàng loạt cho tất cả ảnh trong một thư mục màu (hoặc chỉ 1 `item_no`).
- `POST /api/create_nav`: Tạo `nav.png` (hoặc `nav.webp`) cho bộ phận từ `thumb_<item_number>.png` (ưu tiên) hoặc ảnh gốc `<item_number>` hoặc fallback sang `1.png`.
- `POST /api/auto_create_navs`: Tạo `nav.png` / `nav.webp` hàng loạt cho tất cả các bộ phận `X-Y` trong kit bằng cách lấy ảnh đầu tiên tìm thấy (ưu tiên `thumb_1` / `thumb_N` nhỏ nhất, rồi đến ảnh `1` / `N` nhỏ nhất ở root hoặc thư mục màu con đầu tiên).

#### E. Quản lý Màu sắc (Color Folders)
- `POST /api/flatten_colors`: Gộp tất cả ảnh từ các thư mục màu con ra thư mục gốc bộ phận, đánh số tiếp nối `1, 2, 3...` và xóa các thư mục màu con.
- `POST /api/rename_color_folder`: Đổi tên một thư mục màu con (không áp dụng cho `default`).
- `POST /api/delete_color_folders`: Chuyển danh sách thư mục màu vào `TRASH_DIR`.
- `POST /api/fix_color_code`: Phân tích màu chủ đạo (`get_dominant_color`: lọc alpha > 50, bỏ 20% pixel tối nhất là viền và 10% pixel sáng nhất là highlight, lấy median của phần giữa) từ ảnh đại diện (`1.png`) và tự động đổi tên thư mục màu sang mã HEX tương ứng (xử lý trùng bằng `_2`, `_3`...).
- `POST /api/fix_all_part_colors`: Chạy `get_dominant_color` và đổi tên tự động cho toàn bộ thư mục màu trong một bộ phận.
- `POST /api/fix_colors_by_point`: Đọc màu pixel tại tọa độ `(x, y)` trên ảnh `filename` ở từng thư mục màu và đổi tên tất cả thư mục màu theo mã HEX tại điểm đó.

#### F. Ghép Layer & Chỉnh màu (Merge Layers)
- `POST /api/merge_layers`: Chồng nhiều file ảnh (`selected_files`) theo thứ tự lên canvas (`canvas_width x canvas_height` hoặc lớn hơn nếu ảnh vượt kích thước), áp dụng:
  - Chỉnh màu từng layer (`layer_adjustments`: `target_color` tint theo độ sáng grayscale, `saturation`, `brightness`).
  - Offset tọa độ `(x, y)` từ frontend hoặc `p_config.json` / `metadata.json` (chỉ áp dụng nếu ảnh nhỏ hơn kích thước canvas).
  - Chuyển các file nguồn cũ (và `thumb_*` nếu ở màu default) vào `TRASH_DIR`, lưu thành `<destination_name>.png`, tự tạo `thumb_<destination_name>.png` nếu ở `default`. Hỗ trợ `bulk_apply: true` để áp dụng đồng loạt cho mọi thư mục màu của bộ phận.
- `POST /api/batch_merge_layers`: Thực thi hàng loạt nhiều lệnh ghép (`tasks`) trong một lần gọi (từ Hàng chờ ghép trên UI).

#### G. Kiểm tra & Rà soát lỗi (Diagnostics)
- `POST /api/check_missing_thumbnails`: Quét toàn bộ kit (hoặc 1 kit cụ thể) để tìm các thư mục `X-Y` chưa có file `thumb_*.png`.
- `POST /api/check_corrupted_images`: Gọi `scan_kit()` trong `image_check.py` (chỉ đọc file). Trả về đuôi ảnh kit đang dùng (`formats` cho `main`/`thumb`/`nav`, `main_ext`), ảnh dùng đuôi khác đuôi chính (`odd_files`) và từng ảnh lỗi kèm vị trí + lý do (`issues`): sai đuôi so với nội dung thật, PNG/JPG/WebP bị cắt cụt, dư byte ở cuối, PNG sai CRC, file rỗng. Kết quả được nhớ theo dung lượng + ngày sửa file.
- `POST /api/check_invalid_filenames`: Quét các thư mục `X-Y`, báo lỗi nếu file ảnh không đúng chuẩn `n.ext` (trong root hoặc màu con), `thumb_n.ext` (trong root), hoặc `nav.png`/`nav.webp`.

---

## 4. Chi tiết các Script CLI

1. **`download_neka_kit.py`**:
   - Cú pháp: `python download_neka_kit.py <ID_hoặc_URL> [--y] [--out <thư_mục_lưu>]`
   - Dùng Chrome Headless (Selenium) mở `https://www.neka.cc/composer/<ID>`, lấy `window.__NEXT_DATA__.props.pageProps.kitOnSale`.
   - Giải nén cấu trúc nén đặc thù của Neka (`vocab` + `root_str` mã hóa Base62 với prefix `n|`, `s|`, `a|`, `o|`).
   - Lưu `metadata.json` vào `neka_<kit_id>/`.
   - Tính toán `X` tuần tự dựa trên `layerHeight` -> `zIndex` -> vị trí gốc; `Y` là vị trí gốc (1-based).
   - Tải `nav.png`, `thumb_<N>.png` và các blob ảnh từ `img2.neka.cc` vào `cache_blobs/`, sau đó tạo LUT gradient 256 mức màu từ `tonings` -> `filters` -> `gradients` để tô màu và lưu vào từng thư mục màu `HEX`.
   - Nếu có nhiều hơn 1 blob trong 1 item, ghi nhận tên thư mục vào `separated_layers.json`.
   - Ghi tiến trình vào `%TEMP%/progress_<kit_id>.json`.

2. **`delete_neka_part.py`**:
   - Cú pháp: `python delete_neka_part.py <kit_folder_name> <part_index_y>`
   - Tìm thư mục có `Y == part_y`, chuyển vào `TRASH_DIR`, giảm `X` và `Y` cho các thư mục có `X > target_x` hoặc `Y > part_y` (có retry cho Windows), và cập nhật `separated_layers.json`.

3. **`zip_neka_kit.py`**:
   - Cú pháp: `python zip_neka_kit.py <kit_folder_name>`
   - Tự động nhận diện `neka_<id>` nếu truyền vào `<id>`, nén toàn bộ thư mục thành `<kit_folder>.zip` trong `DATA_DIR`.

4. **`generate_kits_list.py`**:
   - Quét `folder.json` và `DATA_DIR`, xuất ra `kits.json`.

5. **`check_missing_thumbnails.py`**:
   - Quét `DATA_DIR` tìm các thư mục `X-Y` thiếu `thumb_*.png`, in thống kê và lưu `missing_thumbnails_report.json`.

---

## 5. Chi tiết Chức năng Frontend

### 5.1. Trang Tải Neka (`index.html`)
- Nhập ID Neka và đường dẫn lưu tùy chọn (để trống dùng `DATA_DIR` mặc định).
- Gọi `POST /api/download_kit`, đồng thời polling `POST /api/check_progress` mỗi 2 giây để cập nhật thanh tiến trình `%` và trạng thái.
- Khi hoàn tất, tự động tải file `neka_<id>.zip` về máy.

### 5.2. Trình Quản lý & Tạo Nhân vật (`character-creator.html` + `js/character-creator.js`)

#### A. Header & Quản lý Kit
- Liên kết nhanh tới tool Picrew, Neka, Meiker (cập nhật IP LAN động từ `/api/get_ip`).
- Bộ lọc theo danh mục (`#parent-selector` lấy từ `folder.json`), ô tìm kiếm kit (`#kit-search`), danh sách chọn kit (`#kit-selector`).
- **Copy Link (`copyCurrentKitLink`)**: Tạo URL chia sẻ có tham số `?folder=...` được mã hóa XOR (`FOLDER_CIPHER_KEY = "neka_art"`) + Base64 URL-safe.
- **Lưu trạng thái (`localStorage`)**: Tự động lưu kit đang chọn, part đang chọn, item và màu đã chọn cho từng part để khôi phục khi tải lại trang.

#### B. Canvas Nhân vật & Cảnh báo Cấu trúc
- Vẽ nhân vật lên `<canvas id="character-canvas">` theo thứ tự `X` tăng dần. Hỗ trợ ảnh `.png` và `.webp`, dùng `selectedItems` và `selectedColors`.
- **Random (`Z`)**: Chọn ngẫu nhiên item và màu cho các bộ phận.
- **Reset (`X`)**: Xóa toàn bộ layer đang mặc trên canvas.
- **Tải Avatar (`exportCharacter`)**: Xuất canvas ra file PNG tải về máy.
- **Cảnh báo tự động**:
  - Trùng thứ tự `X`, thiếu liên tục `X` hoặc `Y`.
  - Thiếu ảnh trong dãy số (`missing_images`), thiếu ảnh trong thư mục màu (`color_gaps`), thiếu `nav.png`/`nav.webp` (`has_nav`), thiếu `thumb_*` (`missing_thumbs`), mã màu sai định dạng HEX (`invalid_colors`), trùng mã màu trong bộ phận (`duplicate_colors`) hiển thị tại `#structure-warnings`, `#part-thumbnail-warning` và `#color-grid`.
  - Kiểm tra thumbnail bị thiếu (`/api/check_missing_thumbnails`), đuôi ảnh đang dùng và ảnh lỗi (`/api/check_corrupted_images`, hiển thị tại `#image-check-panel`), tên file sai chuẩn (`/api/check_invalid_filenames`).
  - Hiển thị danh sách bộ phận có layer tách (`#separated-layers-info`) và click để nhảy nhanh tới bộ phận đó.

#### C. Khu vực Chọn Bộ phận (`#part-navigation-area` — Focus `1`)
- Sắp xếp hiển thị theo `X` (thứ tự vẽ) hoặc `Y` (ID bộ phận gốc).
- Lọc theo `Z` (`All`, `1`, `2`).
- Dịch chuyển tọa độ (`+1` / `-1`): Tăng/giảm toàn bộ chỉ số `X` hoặc `Y` của các bộ phận.
- **Kéo thả (Drag & Drop)** trực tiếp các icon bộ phận để sắp xếp lại thứ tự và lưu xuống server (`/api/reorder_parts`).
- Nút thao tác toàn kit: Tạo Thumb toàn bộ (`C`), Xóa Thumb toàn bộ (`V`), **Tạo Nav toàn bộ**, Gộp 2 folder, Chọn gộp nhiều folder (hỗ trợ Shift chọn dải).

#### D. Khu vực Chọn Item & Màu sắc (`#item-selector-area` — Focus `2`, `#color-selector-area` — Focus `3`)
- Hiển thị lưới item (`thumb_<N>` hoặc ảnh theo màu đang chọn nếu bật checkbox **Item màu**).
- Các thao tác trên bộ phận hiện tại:
  - **Chi tiết layer**: Mở modal xem cấu trúc layer gốc và `addonTextures` từ `metadata.json`.
  - **Ghép layer**: Mở Merge Modal.
  - **Gộp folder**: Gộp các thư mục màu về thư mục gốc (`/api/flatten_colors`).
  - **Tạo Thumb / Xóa Thumb**: Tạo/xóa thumbnail cho riêng bộ phận đang chọn; hỗ trợ mở **Crop Modal** để cắt vùng tùy chỉnh cho cả thư mục màu.
  - **Tạo Nav (`T`)**: Tạo `nav.png` từ item/thumb đang chọn (hoặc tự động lấy ảnh đầu tiên nếu chưa chọn item).
  - **Xóa layer (`A`)**: Xóa bộ phận hiện tại (`/api/delete_part`).
- **Quản lý Màu sắc**:
  - Hỗ trợ chọn nhiều màu (checkbox), copy danh sách mã màu đã chọn, bỏ chọn tất cả (`Y`), xóa màu đã chọn (`F`), xóa các màu không chọn (`R`).
  - Đổi tên thư mục màu hoặc thư mục bộ phận (`F2`).
  - **Fix màu tự động (`Q`)**: Gọi `/api/fix_all_part_colors` để nhận diện lại mã HEX cho toàn bộ thư mục màu.
  - **Fix màu theo điểm (`E`)**: Mở Color Picker Modal, click chọn 1 điểm trên ảnh để lấy màu và đổi tên đồng loạt các thư mục màu khác (`/api/fix_colors_by_point`).
  - **Sắp xếp ảnh 1->n (`W`)**: Gọi `/api/reorder_images`.

#### E. Các Modal Chuyên dụng
1. **Merge Modal (Ghép layer)**:
   - Chọn ảnh từ thư viện bên trái thêm vào Stack bên phải, xem trước kết quả real-time trên `#merge-preview-canvas` (có nút đổi nền trắng/đen).
   - Chỉnh màu tint (`#color-picker`) cho từng layer trong stack, Random stack, xóa stack.
   - Chế độ **Ghép nhanh** hoặc **Thêm vào hàng chờ** để chạy **Ghép tất cả** (`/api/batch_merge_layers`), có checkbox **Áp dụng tất cả màu**.
2. **Crop Thumbnail Modal**:
   - Hiển thị ảnh mẫu trên `#crop-canvas`, kéo khung cắt `#crop-frame`, chỉnh `Rộng`/`Cao`, khóa tỉ lệ `1:1`, xem tọa độ thực `(X, Y)` và chạy `/api/crop_batch_thumbs`.
3. **File Debug Modal** (mở khi click kiểm tra file của bộ phận):
   - Chia cột `NAV ICON` (upload/xóa `nav`) và danh sách cặp `Ảnh gốc ➡️ Thumb`.
   - Kéo thả ảnh gốc vào ô trống `thumb_N` để tạo nhanh thumbnail.
   - Chọn nhiều item (`Click`, `Ctrl+Click`, `Shift+Click`) để xóa & sắp xếp lại, hoặc nhập danh sách số cần xóa (`1, 3, 4`) với tùy chọn áp dụng cho tất cả thư mục màu (`/api/batch_delete_reorder`).

#### F. Hệ thống Phím tắt (`keydown`)
| Phím | Chức năng | Phím | Chức năng |
| :--- | :--- | :--- | :--- |
| `1` / `2` / `3` | Chuyển vùng focus: Bộ phận / Item / Màu | `Z` | Random nhân vật |
| `Arrow Keys` | Di chuyển chọn Bộ phận / Item / Màu theo vùng focus | `X` | Reset nhân vật |
| `F2` | Đổi tên bộ phận (hoặc màu nếu đang focus vùng màu) | `C` | Tạo thumbnail toàn bộ kit (chạy ở mọi vùng focus) |
| `D` | Tick/bỏ tick checkbox màu đang active | `V` | Xóa thumbnail toàn bộ kit |
| `F` | Xóa các màu đã chọn | `Q` | Fix toàn bộ mã màu của bộ phận |
| `R` | Xóa các màu **không** chọn | `W` | Sắp xếp lại tên ảnh `1->n` |
| `Y` | Bỏ chọn tất cả màu | `E` | Mở modal Fix màu theo điểm |
| `T` | Tạo `nav` cho bộ phận | `A` | Xóa bộ phận (layer) hiện tại |

---

## 6. Quy tắc Code & Lưu ý Phát triển (Code Rules)

1. **An toàn Đường dẫn & Xóa dữ liệu**:
   - Mọi thao tác đọc/ghi file trên server **bắt buộc** đi qua `safe_join(DATA_DIR, ...)` và kiểm tra `validate_id()` để chống Path Traversal.
   - Mọi thao tác xóa file/thư mục của người dùng **phải dùng `move_to_trash()`** (chuyển vào `TRASH_DIR` kèm timestamp), tuyệt đối không xóa vĩnh viễn (`os.remove`/`shutil.rmtree`) trừ file tạm nội bộ (`_tmp_`, `.tmp`).
2. **Chuẩn đặt tên Thư mục & File**:
   - Thư mục bộ phận luôn theo regex `^\d+-\d+(?:-.*)?$` (`X-Y` hoặc `X-Y-Z`). Không được để trùng giá trị `X` giữa các bộ phận trong cùng 1 kit.
   - File ảnh hợp lệ chỉ gồm `<số>.png|webp`, `thumb_<số>.png|webp` (chỉ ở root bộ phận), và `nav.png|webp` (chỉ ở root bộ phận).
3. **Đồng bộ Metadata & JSON phụ trợ**:
   - Khi xóa, đổi tên, gộp hoặc sắp xếp lại thư mục bộ phận, luôn phải cập nhật đồng bộ `separated_layers.json`, `items_merged/` (nếu có) và `metadata.json` (đối với gộp nhiều thư mục).
4. **Đổi tên hàng loạt trên Windows**:
   - Khi reorder thư mục hoặc file ảnh có khả năng trùng tên (ví dụ `1` ↔ `2`), bắt buộc phải đổi qua tên tạm (`.tmp` hoặc `reorder_tmp_`) ở Pass 1 rồi mới đổi sang tên đích ở Pass 2.
5. **Proxy Ảnh qua `/downloads/`**:
   - Frontend không bao giờ truy cập trực tiếp đường dẫn UNC `\\MR-NQC155\...`; mọi URL ảnh đều phải đi qua `/downloads/<kit_folder>/...` kèm query `?v=<timestamp>` khi cần chống cache sau khi chỉnh sửa ảnh.
