# Feature Specification: MCP Server cho Tự động hóa Tạo Task qua AI Agent

**Feature Branch**: `003-mcp-task-automation`

**Created**: 2026-12-22

**Status**: Draft

**Input**: User description: "Tôi muốn tạo 1 MCP server để AI Agent có thế kết nối vào để tạo task tự động khi người dùng chat với ai agent để tiếp kiệm thời gian cho nhóm trưởng"

## Clarifications

### Session 2026-12-22

- Q: Trong phiên bản đầu tiên (v1), AI Agent nên được phép thực hiện những thao tác ghi dữ liệu nào lên task ngoài việc tra cứu ngữ cảnh? → A: Chỉ tạo task mới (đơn lẻ và hàng loạt); không cho phép chỉnh sửa hay xóa task đã tồn tại.
- Q: Khóa truy cập MCP nên được giới hạn phạm vi ở cấp độ nào và ai được phép tạo khóa này? → A: Gắn theo tài khoản người dùng (một khóa truy cập được tất cả các Workspace mà người dùng tham gia); mọi thành viên đều tự tạo được khóa.
- Q: Các AI Agent sẽ kết nối tới MCP Server của Meetly theo phương thức nào là chính? → A: Máy chủ từ xa (Remote MCP qua mạng) — kết nối bằng địa chỉ máy chủ và khóa cá nhân; dùng được cho cả AI Agent trên web/cloud, chatbot nội bộ lẫn ứng dụng desktop/IDE.
- Q: Khóa truy cập MCP nên có chính sách hết hạn như thế nào? → A: Người dùng chọn thời hạn khi tạo (30 ngày, 90 ngày, 1 năm hoặc không hết hạn), mặc định 90 ngày, và luôn thu hồi thủ công được bất kỳ lúc nào.
- Q: Khi AI Agent tạo hàng loạt nhiều task cùng lúc và gán cho thành viên, hệ thống thông báo hiện có của Meetly nên hoạt động như thế nào? → A: Gửi thông báo riêng lẻ cho từng task giống hệt khi tạo thủ công trên giao diện web.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Kết nối AI Agent và Tra cứu Ngữ cảnh Công việc (Priority: P1)

Với tư cách là một nhóm trưởng hoặc thành viên sử dụng trợ lý AI bên ngoài, tôi muốn kết nối AI Agent của mình với Meetly thông qua máy chủ MCP bằng thông tin xác thực cá nhân, để AI Agent có thể đọc danh sách Workspace, Project và thành viên mà tôi có quyền truy cập, từ đó hiểu đúng ngữ cảnh trước khi tạo công việc.

**Why this priority**: Đây là nền tảng bắt buộc cho mọi thao tác tự động hóa. Nếu AI Agent không thể xác thực và tra cứu đúng Workspace, Project và thành viên, mọi yêu cầu tạo task từ hội thoại tự nhiên đều dễ bị sai dự án, sai người nhận hoặc thất bại.

**Independent Test**: Kết nối một AI Agent tương thích MCP bằng khóa truy cập của người dùng hợp lệ và yêu cầu liệt kê các Workspace, Project và thành viên trong một Workspace. Xác nhận kết quả chỉ trả về đúng các không gian làm việc và thành viên mà người dùng đó có quyền xem.

**Acceptance Scenarios**:

1. **Given** một người dùng hợp lệ đã thiết lập kết nối MCP cho AI Agent, **When** AI Agent yêu cầu danh sách Workspace mà người dùng tham gia, **Then** hệ thống trả về đầy đủ danh sách Workspace (mã định danh, tên) thuộc quyền truy cập của người dùng đó và không để lộ Workspace của người khác.
2. **Given** AI Agent đã xác định được một Workspace cụ thể, **When** AI Agent yêu cầu danh sách Project và danh sách thành viên trong Workspace đó, **Then** hệ thống trả về danh sách Project và thông tin cơ bản của thành viên (mã định danh, tên, email, vai trò) để AI Agent đối chiếu với tên gọi tự nhiên trong đoạn chat.
3. **Given** một AI Agent sử dụng thông tin xác thực không hợp lệ hoặc đã bị thu hồi, **When** AI Agent gửi bất kỳ yêu cầu tra cứu nào, **Then** hệ thống từ chối truy cập ngay lập tức với thông báo lỗi rõ ràng.

---

### User Story 2 - Tạo Task Tự động từ Hội thoại với AI Agent (Priority: P1)

Với tư cách là nhóm trưởng đang trao đổi với AI Agent trong khung chat, tôi muốn chỉ cần mô tả yêu cầu công việc bằng ngôn ngữ tự nhiên (ví dụ: giao việc gì, cho ai, dự án nào, hạn chót khi nào, mức độ ưu tiên ra sao) để AI Agent tự động tạo task trực tiếp trên Meetly mà tôi không cần mở ứng dụng nhập tay từng trường.

**Why this priority**: Đây là giá trị cốt lõi của tính năng, giải quyết trực tiếp bài toán tiết kiệm thời gian giao việc thủ công cho nhóm trưởng.

**Independent Test**: Gửi một yêu cầu tạo task qua MCP với thông tin đầy đủ (tên task, dự án, mô tả, độ ưu tiên, hạn hoàn thành, người thực hiện) và kiểm tra task mới xuất hiện chính xác trên bảng công việc của Meetly với đầy đủ thông tin cùng liên kết truy cập.

**Acceptance Scenarios**:

1. **Given** AI Agent đã xác thực dưới quyền một thành viên có quyền tạo task trong Project mục tiêu, **When** AI Agent gửi yêu cầu tạo một task với tiêu đề, Project, mô tả, độ ưu tiên, hạn hoàn thành và người thực hiện, **Then** hệ thống tạo task thành công, lưu vào đúng Project, và trả về thông tin chi tiết của task mới kèm đường dẫn mở trực tiếp trên Meetly.
2. **Given** người dùng trong đoạn chat chỉ nêu tiêu đề công việc và Project mà không nói rõ trạng thái hoặc độ ưu tiên, **When** AI Agent gửi yêu cầu tạo task với các trường tối thiểu, **Then** hệ thống áp dụng giá trị mặc định hợp lệ (trạng thái `TODO`, độ ưu tiên `MEDIUM`) và tạo task thành công.
3. **Given** AI Agent gửi yêu cầu gán task cho một người không thuộc Workspace hoặc chỉ định một Project không tồn tại, **When** hệ thống kiểm tra dữ liệu đầu vào, **Then** hệ thống không tạo task lỗi, đồng thời trả về thông báo lỗi cụ thể chỉ rõ trường không hợp lệ để AI Agent có thể tự điều chỉnh hoặc hỏi lại người dùng.

---

### User Story 3 - Tạo Nhiều Task Hàng loạt từ Một Đoạn Hội thoại (Priority: P2)

Với tư cách là nhóm trưởng vừa trao đổi xong một kế hoạch sprint, ý tưởng tính năng hoặc danh sách việc cần làm với AI Agent, tôi muốn AI Agent có thể tạo nhiều task cùng lúc từ một cuộc hội thoại và báo cáo lại kết quả tổng hợp để tôi kiểm soát nhanh toàn bộ đầu việc vừa giao.

**Why this priority**: Trong thực tế, nhóm trưởng thường chia nhỏ một yêu cầu lớn thành 3–10 đầu việc cùng lúc. Hỗ trợ tạo nhiều task liên tiếp hoặc theo lô giúp nhân đôi hiệu quả tiết kiệm thời gian và đảm bảo báo cáo rõ ràng.

**Independent Test**: Gửi yêu cầu tạo một danh sách gồm 5 task (trong đó cố tình có 1 task thiếu thông tin hợp lệ hoặc sai người thực hiện) qua MCP và kiểm tra 4 task hợp lệ được tạo thành công, 1 task lỗi được báo rõ nguyên nhân mà không làm mất kết quả của các task hợp lệ.

**Acceptance Scenarios**:

1. **Given** nhóm trưởng yêu cầu AI Agent tạo 5 đầu việc từ một bản kế hoạch trong chat, **When** AI Agent gửi yêu cầu tạo hàng loạt task hợp lệ vào Meetly, **Then** cả 5 task đều được tạo đúng thứ tự và hệ thống trả về danh sách tóm tắt gồm mã task, tiêu đề, người phụ trách và đường dẫn của từng task.
2. **Given** một yêu cầu tạo nhiều task trong đó có một số mục hợp lệ và một số mục không hợp lệ (ví dụ: sai định dạng ngày hết hạn hoặc sai thành viên), **When** hệ thống xử lý yêu cầu, **Then** các task hợp lệ vẫn được tạo thành công và phản hồi chỉ rõ từng mục thành công cũng như lý do thất bại của từng mục lỗi.

---

### User Story 4 - Quản lý Quyền Truy cập và Kiểm soát Kết nối AI Agent (Priority: P2)

Với tư cách là người dùng hoặc nhóm trưởng, tôi muốn có thể tạo mới, xem danh sách và thu hồi ngay lập tức khóa truy cập (token) dùng cho AI Agent kết nối vào MCP Server, đồng thời mọi thao tác của AI Agent đều tuân thủ đúng quyền hạn của tôi trong Meetly để đảm bảo an toàn dữ liệu nhóm.

**Why this priority**: Khi cho phép AI Agent bên ngoài tự động ghi dữ liệu vào hệ thống quản lý công việc, khả năng thu hồi quyền kịp thời và đảm bảo phân quyền chặt chẽ là yêu cầu sống còn về bảo mật.

**Independent Test**: Tạo một khóa truy cập cá nhân cho MCP, dùng khóa đó tạo task thành công, sau đó thu hồi khóa và xác nhận mọi yêu cầu tiếp theo dùng khóa cũ đều bị từ chối ngay lập tức.

**Acceptance Scenarios**:

1. **Given** người dùng đang đăng nhập trên Meetly, **When** người dùng tạo một khóa truy cập mới cho AI Agent (có đặt tên gợi nhớ, ví dụ: "Cursor cá nhân" hoặc "Trợ lý nhóm trưởng"), **Then** hệ thống cấp khóa truy cập một lần duy nhất và hiển thị trạng thái hoạt động trong danh sách khóa của người dùng.
2. **Given** một khóa truy cập đang hoạt động bị lộ hoặc không còn sử dụng, **When** người dùng chọn thu hồi khóa đó, **Then** khóa lập tức mất hiệu lực và mọi kết nối MCP sử dụng khóa này bị từ chối.
3. **Given** một người dùng không thuộc Workspace B, **When** AI Agent kết nối bằng khóa của người dùng đó cố gắng đọc hoặc tạo task trong Workspace B, **Then** hệ thống từ chối thao tác và không tiết lộ sự tồn tại của Workspace B.

---

### User Story 5 - Tra cứu Task Hiện có để Tránh Tạo Trùng (Priority: P3)

Với tư cách là nhóm trưởng, tôi muốn AI Agent có thể kiểm tra nhanh danh sách các task đang tồn tại trong một Project (lọc theo từ khóa, trạng thái hoặc người thực hiện) trước khi tạo task mới, nhằm tránh tình trạng tạo nhiều task trùng lặp nội dung trên bảng công việc.

**Why this priority**: Giúp tăng độ chính xác và sạch sẽ cho bảng công việc khi nhóm trưởng giao việc liên tục qua nhiều phiên chat khác nhau, nhưng có thể triển khai sau khi luồng tạo task cốt lõi đã hoàn chỉnh.

**Independent Test**: Yêu cầu AI Agent tìm kiếm các task đang ở trạng thái `TODO` hoặc chứa từ khóa cụ thể trong một Project qua MCP và xác nhận danh sách trả về khớp với dữ liệu hiện có trên Meetly.

**Acceptance Scenarios**:

1. **Given** một Project đã có sẵn nhiều task với các trạng thái khác nhau, **When** AI Agent tra cứu task theo từ khóa hoặc bộ lọc (trạng thái, người thực hiện), **Then** hệ thống trả về danh sách các task khớp điều kiện với thông tin tóm tắt (mã, tiêu đề, trạng thái, độ ưu tiên, người phụ trách, hạn chót).
2. **Given** nhóm trưởng yêu cầu tạo một task có tiêu đề gần giống một task đang mở, **When** AI Agent tra cứu trước các task hiện có trong Project, **Then** AI Agent có đủ dữ liệu để phát hiện task trùng và xác nhận lại với nhóm trưởng trước khi tạo mới.

---

### Edge Cases

- **Trùng tên thành viên hoặc tên Project**: Khi trong cùng một Workspace có nhiều thành viên hoặc Project có tên gần giống nhau, hệ thống trả về đầy đủ thông tin phân biệt (mã định danh, email, tên đầy đủ) để AI Agent hỏi lại người dùng thay vì tự đoán sai.
- **Định dạng thời gian hoặc múi giờ không đồng nhất**: Khi người dùng chat theo ngôn ngữ tự nhiên (như "thứ Sáu tuần này", "cuối ngày mai") và AI Agent gửi hạn hoàn thành chưa đúng chuẩn, hệ thống kiểm tra và trả về thông báo định dạng yêu cầu rõ ràng thay vì lưu sai ngày.
- **Yêu cầu tạo trùng lặp do AI Agent thử lại (retry)**: Khi kết nối mạng chập chờn khiến AI Agent gửi lặp lại cùng một yêu cầu tạo task trong thời gian rất ngắn, hệ thống có cơ chế nhận diện hoặc hướng dẫn rõ để giảm thiểu việc sinh ra các task bản sao ngoài ý muốn.
- **Giới hạn kích thước lô tạo task**: Khi AI Agent gửi một yêu cầu tạo quá nhiều task cùng lúc (vượt ngưỡng an toàn, ví dụ quá 20 task trong một lần gọi), hệ thống từ chối với thông báo giới hạn rõ ràng để tránh quá tải và tránh AI tạo nhầm hàng loạt rác vào dự án.
- **Người dùng bị xóa khỏi Workspace sau khi đã cấp khóa MCP**: Khi người dùng không còn là thành viên của Workspace, hệ thống kiểm tra quyền trực tiếp theo trạng thái hiện tại ở mỗi yêu cầu và lập tức chặn quyền truy cập vào Workspace đó dù khóa MCP cá nhân vẫn còn hiệu lực cho các Workspace khác.
- **Tiêu đề task rỗng hoặc quá dài**: Hệ thống kiểm tra độ dài hợp lệ của tiêu đề và mô tả, từ chối các giá trị rỗng hoặc vượt giới hạn với thông báo dễ hiểu.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST cung cấp một Remote MCP Server hoạt động qua mạng tuân thủ chuẩn Model Context Protocol, cho phép các AI Agent tương thích (trên web/cloud, chatbot nội bộ, ứng dụng desktop và IDE) kết nối trực tiếp bằng địa chỉ máy chủ và khóa truy cập cá nhân mà không cần cài đặt phần mềm cục bộ.
- **FR-002**: Hệ thống MUST yêu cầu xác thực cho mọi yêu cầu gửi tới MCP Server bằng khóa truy cập cá nhân gắn ở cấp tài khoản người dùng Meetly (áp dụng cho toàn bộ các Workspace mà người dùng đó đang tham gia).
- **FR-003**: Hệ thống MUST thực thi cơ chế phân quyền theo đúng vai trò và tư cách thành viên hiện tại của người dùng trong từng Workspace và Project; AI Agent không bao giờ được phép truy cập hoặc tạo dữ liệu vượt quá quyền của chủ sở hữu khóa.
- **FR-004**: Hệ thống MUST cung cấp khả năng tra cứu danh sách Workspace mà người dùng hiện tại tham gia.
- **FR-005**: Hệ thống MUST cung cấp khả năng tra cứu danh sách Project thuộc một Workspace cụ thể mà người dùng có quyền truy cập.
- **FR-006**: Hệ thống MUST cung cấp khả năng tra cứu danh sách thành viên thuộc một Workspace (bao gồm mã định danh, tên, email và vai trò) để AI Agent ánh xạ chính xác người được giao việc.
- **FR-007**: Hệ thống MUST cung cấp khả năng tạo mới một task trong một Project cụ thể với các thuộc tính: tiêu đề (bắt buộc), Project (bắt buộc), mô tả (tùy chọn), trạng thái (mặc định `TODO`, hỗ trợ `BACKLOG`, `TODO`, `IN_PROGRESS`, `IN_REVIEW`, `DONE`), độ ưu tiên (mặc định `MEDIUM`, hỗ trợ `LOW`, `MEDIUM`, `HIGH`, `URGENT`), nhãn (tùy chọn), hạn hoàn thành (tùy chọn) và danh sách người thực hiện (tùy chọn).
- **FR-008**: Hệ thống MUST cung cấp khả năng tạo nhiều task trong một lần yêu cầu (tối đa 20 task mỗi lần) và trả về kết quả chi tiết cho từng mục (thành công kèm thông tin task, hoặc thất bại kèm lý do cụ thể) theo cơ chế xử lý độc lập từng mục.
- **FR-009**: Hệ thống MUST trả về đầy đủ thông tin xác nhận sau khi tạo task thành công, bao gồm mã định danh task, tiêu đề, trạng thái, độ ưu tiên, người thực hiện, hạn hoàn thành và đường dẫn trực tiếp để người dùng mở task đó trên Meetly.
- **FR-010**: Hệ thống MUST cung cấp khả năng tìm kiếm và liệt kê các task hiện có trong một Project theo các tiêu chí lọc (từ khóa, trạng thái, độ ưu tiên, người thực hiện) nhằm hỗ trợ kiểm tra trùng lặp và nắm bắt ngữ cảnh.
- **FR-011**: Hệ thống MUST cho phép mọi thành viên có tài khoản Meetly hợp lệ tự tạo khóa truy cập cá nhân dành cho MCP với tùy chọn thời hạn (30 ngày, 90 ngày mặc định, 1 năm, hoặc không hết hạn), xem danh sách khóa (kèm tên gợi nhớ, thời điểm tạo, thời điểm hết hạn, thời điểm sử dụng gần nhất) và thu hồi thủ công bất kỳ lúc nào; khóa hết hạn hoặc bị thu hồi phải mất hiệu lực ngay lập tức.
- **FR-012**: Hệ thống MUST ghi nhận nhật ký hoạt động (audit log) cho mọi thao tác tạo task thông qua MCP, bao gồm người dùng sở hữu khóa, khóa đã sử dụng, thời điểm thực hiện và mã task được tạo.
- **FR-013**: Hệ thống MUST trả về thông báo lỗi có cấu trúc, rõ ràng và mang tính hướng dẫn (chỉ rõ trường thiếu, giá trị không hợp lệ hoặc lỗi quyền) để AI Agent có thể tự khắc phục hoặc phản hồi chính xác cho nhóm trưởng.
- **FR-014**: Hệ thống MUST tự động kích hoạt quy trình thông báo hiện có của Meetly riêng lẻ cho từng task mới được tạo thành công và gán cho thành viên qua MCP (áp dụng cho cả tạo đơn lẻ và tạo hàng loạt), đảm bảo trải nghiệm nhất quán hoàn toàn với việc tạo task thủ công trên giao diện web.
- **FR-015**: Hệ thống MUST giới hạn thao tác ghi dữ liệu trong v1 ở mức chỉ tạo task mới (đơn lẻ và hàng loạt) và không cung cấp bất kỳ công cụ MCP nào cho phép chỉnh sửa hoặc xóa task đã tồn tại.

### Key Entities *(include if feature involves data)*

- **MCP Access Token (Khóa truy cập MCP)**: Thông tin xác thực cá nhân gắn ở cấp tài khoản người dùng (bao phủ mọi Workspace mà người dùng tham gia), do bất kỳ thành viên Meetly hợp lệ nào tự tạo để cấp quyền kết nối cho AI Agent. Bao gồm: mã định danh, tên gợi nhớ, chủ sở hữu (người dùng Meetly), trạng thái (đang hoạt động / đã hết hạn / đã thu hồi), ngày tạo, thời điểm hết hạn (30 ngày, 90 ngày mặc định, 1 năm hoặc không hết hạn) và thời điểm sử dụng gần nhất.
- **Workspace (Không gian làm việc)**: Đơn vị tổ chức cấp cao nhất chứa các thành viên và dự án; xác định ranh giới quyền truy cập của người dùng.
- **Project (Dự án)**: Nhóm công việc trực thuộc một Workspace, là nơi chứa các task được tạo bởi AI Agent.
- **Member (Thành viên)**: Người dùng thuộc một Workspace với vai trò xác định (`ADMIN` hoặc `MEMBER`), có thể được gán làm người thực hiện task.
- **Task (Công việc)**: Đơn vị công việc được tạo tự động qua MCP, gồm tiêu đề, mô tả, trạng thái, độ ưu tiên, danh sách nhãn, hạn hoàn thành, vị trí trên bảng, người thực hiện, Project và Workspace trực thuộc.
- **MCP Audit Entry (Bản ghi nhật ký MCP)**: Bản ghi theo dõi các thao tác ghi dữ liệu thực hiện qua MCP, gắn với người dùng, khóa truy cập, hành động, thời điểm và đối tượng task chịu tác động.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Nhóm trưởng có thể hoàn tất việc giao một task mới thông qua hội thoại với AI Agent và nhìn thấy task xuất hiện trên Meetly trong vòng dưới 15 giây (kể từ lúc gửi yêu cầu trong chat).
- **SC-002**: Thời gian nhóm trưởng dành để tạo một lô 5 task từ nội dung trao đổi giảm ít nhất 70% so với việc mở giao diện Meetly và nhập tay từng task.
- **SC-003**: Ít nhất 95% yêu cầu tạo task có đủ thông tin hợp lệ từ AI Agent được thực thi thành công ngay trong lần gọi đầu tiên mà không cần nhóm trưởng phải vào Meetly chỉnh sửa lại trường cơ bản (tiêu đề, dự án, người nhận, độ ưu tiên).
- **SC-004**: 100% yêu cầu truy cập trái phép (khóa sai, khóa đã thu hồi, hoặc cố tình truy cập Workspace/Project ngoài quyền hạn của chủ sở hữu khóa) đều bị từ chối và không làm lộ dữ liệu.
- **SC-005**: Việc thu hồi một khóa truy cập có hiệu lực trong vòng dưới 5 giây, ngăn chặn mọi yêu cầu tiếp theo từ AI Agent sử dụng khóa đó.
- **SC-006**: 100% task được tạo qua MCP đều có thể truy vết đầy đủ người sở hữu khóa và thời điểm tạo trong nhật ký hoạt động.

## Assumptions

- **Phạm vi phiên bản đầu tiên (v1)**: Tập trung vào việc kết nối an toàn, tra cứu ngữ cảnh (Workspace, Project, Member, danh sách Task hiện có) và tạo task tự động (đơn lẻ và hàng loạt). Mọi thao tác chỉnh sửa hoặc xóa task đã tồn tại, cũng như quản lý cuộc họp/biên bản qua MCP, nằm ngoài phạm vi v1.
- **Đối tượng người dùng**: Mọi thành viên có tài khoản Meetly hợp lệ (đặc biệt là nhóm trưởng có vai trò `ADMIN` hoặc thành viên có quyền tạo task trong Workspace) đều có thể tạo khóa cá nhân để kết nối AI Agent của mình.
- **Xác nhận trước khi tạo task**: Việc hỏi xác nhận người dùng trước khi gọi công cụ tạo task (ví dụ khi nội dung chat còn mơ hồ) được điều phối tự nhiên bởi AI Agent phía người dùng thông qua mô tả rõ ràng của các công cụ MCP; phía Meetly đảm bảo kiểm tra hợp lệ dữ liệu và giới hạn số lượng tối đa mỗi lô (20 task).
- **Tương thích AI Agent**: MCP Server hướng tới hỗ trợ các AI Agent/Client phổ biến tuân thủ chuẩn Model Context Protocol (như trợ lý chat trên máy tính, IDE tích hợp AI, hoặc AI Agent nội bộ của nhóm).
- **Tái sử dụng nghiệp vụ hiện có**: Việc tạo task qua MCP tuân theo toàn bộ quy tắc nghiệp vụ hiện hành của Meetly (trạng thái, độ ưu tiên, vị trí trên bảng Kanban, kiểm tra thành viên thuộc Workspace và thông báo giao việc).
