import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import type { SettingsTabProps } from "../../types/groupSpace.types";

export default function SettingsTab({
  groupName,
  onDissolve,
}: SettingsTabProps) {
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState(false);
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-gray-900">Thông tin nhóm</h2>
        <Input defaultValue={groupName} />
        <textarea
          className="min-h-24 w-full rounded-lg border border-gray-200 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary-600"
          defaultValue="Không gian học tập chung của nhóm."
        />
        <Button>Lưu thay đổi</Button>
      </Card>
      <Card className="space-y-4 border-red-100 bg-red-50/30">
        <h2 className="text-lg font-semibold text-red-600">
          Khu vực nguy hiểm
        </h2>
        <p className="text-sm text-gray-600">
          Nhóm sẽ chuyển sang chế độ chỉ xem trong 24 giờ. Chủ nhóm có thể hủy yêu cầu.
          Thành viên có quyền đầy đủ được lưu tài liệu về kho cá nhân.
          Khi giải tán, bản nhóm của người đã rời nhóm sẽ bị xóa vĩnh viễn.
        </p>
        {error && <p role="alert" className="text-sm text-red-600">Không thể yêu cầu giải tán nhóm.</p>}
        {confirm ? <div className="flex gap-2">
          <Button variant="outline" onClick={() => setConfirm(false)}>Quay lại</Button>
          <Button variant="danger" onClick={() => void onDissolve().catch(() => setError(true))}>
            Xác nhận giải tán
          </Button>
        </div> : <Button variant="danger" onClick={() => setConfirm(true)}>Giải tán nhóm</Button>}
      </Card>
    </div>
  );
}
