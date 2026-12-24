# Bộ kiểm thử hỏi đáp RAG tiếng Việt

## Cây và cây nhị phân

Cây là một cấu trúc dữ liệu gồm các nút và các cạnh nối giữa các nút. Cây có thể được định nghĩa đệ quy từ một nút gốc và các cây con.

Tập rỗng cũng được coi là một cây và gọi là cây rỗng.

Cây nhị phân là một cây trong đó mỗi nút có nhiều nhất hai cây con, được gọi là cây con trái và cây con phải.

Cây nhị phân tìm kiếm (BST) là cây nhị phân trong đó với mỗi nút, mọi khóa trong cây con trái nhỏ hơn khóa của nút và mọi khóa trong cây con phải lớn hơn khóa của nút.

Nút gốc là nút không có cha.

Nút lá là nút không có con.

Trong cây nhị phân tìm kiếm, giá trị nhỏ nhất nằm ở nút ngoài cùng bên trái và giá trị lớn nhất nằm ở nút ngoài cùng bên phải.

## Mô tả đệ quy

Giả sử ta có n là một nút đơn độc và k cây T1, T2, ..., Tk với các gốc khác nhau. Khi đó cây T được tạo bởi một nút gốc n nối với k cây con T1, T2, ..., Tk.

## Các bước duyệt cây

Phép duyệt Preorder được thực hiện theo các bước sau:

1. Thăm nút gốc.
2. Duyệt cây con trái theo Preorder.
3. Duyệt cây con phải theo Preorder.

Phép duyệt Inorder được thực hiện theo thứ tự duyệt cây con trái, thăm nút gốc, rồi duyệt cây con phải.

## Trường hợp không có căn cứ

Tài liệu này không nêu màu sắc yêu thích của người dùng, ngày sinh của người dùng hoặc giá trị Preorder của một cây minh họa cụ thể khi hình minh họa không được cung cấp.
