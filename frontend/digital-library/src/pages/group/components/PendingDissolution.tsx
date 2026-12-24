import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { groupService } from "@/services/groupService";
import { useGroupDocuments } from "../hooks/useGroupDocuments";
import type { Workspace } from "@/types/group";

interface PendingDissolutionProps {
  workspace: Workspace;
  owner: boolean;
  canSave: boolean;
}

export default function PendingDissolution({ workspace, owner, canSave }: PendingDissolutionProps) {
  const client = useQueryClient();
  const [now, setNow] = useState(Date.now);
  const [saved, setSaved] = useState<Set<number>>(new Set());
  const group = workspace.id;
  const deadline = Date.parse(workspace.dissolve_at ?? "");
  const remaining = deadline - now;
  const active = remaining > 0;
  const { documents, docsLoading, isError, hasNextPage, fetchNextPage, isFetchingNextPage } =
    useGroupDocuments(group, active);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const refresh = () => client.invalidateQueries({ queryKey: ["group", group] });
  const cancel = useMutation({
    mutationFn: () => groupService.cancelDissolution(group),
    onSettled: () => client.invalidateQueries(),
  });
  const save = useMutation({
    mutationFn: (id: number) => groupService.saveToPersonal(group, id),
    onSuccess: (_, id) => {
      setSaved(prev => new Set([...prev, id]));
      void client.invalidateQueries({ queryKey: ["documents", "personal"] });
    },
    onError: refresh,
  });

  return (
    <div className="space-y-5">
      <Link to="/groups" className="text-sm text-primary-700">Quay lại danh sách nhóm</Link>
      <Card className="space-y-3 p-5">
        <h1 className="text-xl font-semibold">{workspace.name}</h1>
        <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          {active ? <>
            <p className="font-semibold">Nhóm sẽ giải tán lúc {new Date(deadline).toLocaleString("vi-VN")}</p>
            <p>Còn {Math.floor(remaining / 3600000)} giờ {Math.floor(remaining / 60000) % 60} phút.
              {canSave ? " Bạn có thể xem và lưu tài liệu về kho cá nhân." : " Bạn chỉ có quyền xem."}</p>
            {owner && <Button variant="outline" disabled={cancel.isPending} onClick={() => cancel.mutate()}>
              Hủy giải tán
            </Button>}
          </> : <p>Đã hết thời gian chờ. Hệ thống đang hoàn tất giải tán nhóm.</p>}
          {(save.isError || cancel.isError) && <p role="alert">Không thể hoàn tất thao tác. Vui lòng kiểm tra lại quyền và thời hạn.</p>}
        </div>
        {active && <>
          {docsLoading && <p>Đang tải tài liệu…</p>}
          {isError && <p role="alert">Không thể tải tài liệu của nhóm.</p>}
          {!docsLoading && !isError && documents.length === 0 && <p>Nhóm chưa có tài liệu.</p>}
          {documents.map(doc => (
            <div key={doc.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-100 py-3">
              <Link className="min-w-0 flex-1 break-words text-sm font-medium text-primary-700 hover:underline"
                to={`/groups/${group}/${doc.is_bundle ? "bundle" : "documents"}/${doc.id}`}>
                {doc.title}
                <span className="block text-xs text-gray-500">{doc.owner?.full_name || doc.owner?.username}</span>
              </Link>
              {canSave && <Button variant="outline" size="sm" disabled={save.isPending || saved.has(doc.id)}
                onClick={() => save.mutate(doc.id)}>
                {saved.has(doc.id) ? "Đã lưu" : "Lưu về cá nhân"}
              </Button>}
            </div>
          ))}
          {hasNextPage && <Button variant="outline" disabled={isFetchingNextPage} onClick={() => void fetchNextPage()}>Xem thêm</Button>}
        </>}
      </Card>
    </div>
  );
}
