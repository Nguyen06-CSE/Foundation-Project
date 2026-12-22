import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { Button } from "@/components/ui/Button";
import api from "@/services/api";
import { formatSize } from "@/utils/formatSize";
import type { DocCardType } from "./PersonalDocumentsSection";

interface VersionModalProps {
  doc: DocCardType;
  onClose: () => void;
}

interface Version {
  id: number;
  version_no: number;
  file_size: number | null;
  created_at: string;
  note: string | null;
  file_path: string;
  file_extension?: string;
}

export default function VersionModal({ doc, onClose }: VersionModalProps) {
  const client = useQueryClient();
  const path = "/document-versions/" + doc.id;
  const [file, setFile] = useState<File>();
  const [note, setNote] = useState("");
  const [downloadError, setDownloadError] = useState(false);
  const history = useQuery({
    queryKey: ["document-versions", doc.id],
    queryFn: async () => (await api.get<Version[]>(path)).data,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    gcTime: 0,
  });
  const suffix = history.data?.[0]?.file_extension ?? "";
  const extension = /^\.[a-z0-9]+$/i.test(suffix) ? suffix : "";
  const save = useMutation({
    mutationFn: async (restore?: Version) => {
      const body = new FormData();
      body.append("expected_version_no", String(history.data?.[0]?.version_no ?? 0));
      if (!restore && file) {
        body.append("file", file);
        if (note.trim()) body.append("note", note.trim());
      }
      await api.post(restore ? path + "/" + restore.id + "/restore" : path, body, { timeout: 120000 });
    },
    onSuccess: async () => {
      void client.invalidateQueries({ queryKey: ["documents"] });
      setFile(undefined);
      setNote("");
      await history.refetch();
    },
  });
  const detail = isAxiosError(save.error) ? save.error.response?.data?.detail : null;

  async function download(v: Version) {
    setDownloadError(false);
    try {
      const { data } = await api.get<Blob>(v.file_path, { responseType: "blob", timeout: 120000 });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(data);
      const name = extension && doc.name.toLowerCase().endsWith(extension)
        ? doc.name.slice(0, -extension.length) : doc.name;
      link.download = name + "-V" + v.version_no + extension;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch {
      setDownloadError(true);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4 backdrop-blur-sm">
      <section role="dialog" aria-modal="true" aria-label="Phiên bản tài liệu"
        className="max-h-[90vh] w-full max-w-lg space-y-4 overflow-auto rounded-2xl bg-white p-6 text-sm shadow-xl">
        <header>
          <h3 className="text-lg font-bold text-gray-900">Phiên bản tài liệu</h3>
          <p className="break-words text-gray-600">{doc.name}</p>
        </header>
        {history.isLoading && <p>Đang tải lịch sử…</p>}
        {history.isError && <button onClick={() => history.refetch()}>Không tải được lịch sử. Thử lại</button>}
        {history.data && history.isSuccess && <>
          <fieldset disabled={save.isPending || history.isFetching} className="space-y-3">
            <label className="block font-medium">
              Chọn tệp mới {extension}
              <input key={history.dataUpdatedAt} type="file" accept={extension || undefined}
                className="mt-2 block w-full file:mr-3 file:rounded-lg file:border-0 file:bg-primary-50 file:px-3 file:py-2 file:text-primary-700"
                onChange={e => setFile(e.target.files?.[0])} />
            </label>
            <input value={note} onChange={e => setNote(e.target.value)} maxLength={255}
              placeholder="Ghi chú thay đổi (không bắt buộc)" aria-label="Ghi chú thay đổi"
              className="w-full rounded-lg border border-gray-300 px-3 py-2" />
            <Button disabled={!file || save.isPending} onClick={() => save.mutate(undefined)}>Tải phiên bản mới lên</Button>
            <p className="text-gray-500">Giữ tối đa 5 phiên bản, gồm cả bản hiện tại. Khôi phục sẽ tạo một phiên bản mới.</p>
            {!history.data.length && <p>Chưa có lịch sử phiên bản.</p>}
            {history.data.map((v, i) => (
              <div key={v.id} className="flex flex-wrap items-center gap-3 border-t border-gray-100 pt-3">
                <div className="min-w-0 flex-1">
                  <strong>V{v.version_no} {i === 0 && "· Hiện tại"}</strong>
                  <p className="text-xs text-gray-500">{new Date(v.created_at).toLocaleString("vi-VN")} {v.file_size != null && formatSize(v.file_size)}</p>
                  <p className="break-words">{v.note}</p>
                </div>
                <button className="text-primary-700" onClick={() => download(v)}>Tải xuống</button>
                {i > 0 && <button className="text-primary-700" onClick={() => {
                  if (window.confirm("Khôi phục V" + v.version_no + " thành bản mới?")) save.mutate(v);
                }}>Khôi phục</button>}
              </div>
            ))}
          </fieldset>
        </>}
        {downloadError && <p role="alert">Không thể tải tệp.</p>}
        {save.isPending && <p role="status">Đang lưu…</p>}
        {save.isSuccess && <p role="status">Đã lưu phiên bản mới.</p>}
        {save.isError && <p role="alert" className="text-red-600">{typeof detail === "string" ? detail : "Không thể lưu phiên bản."} Đóng và mở lại để tải lịch sử mới nhất.</p>}
        <Button variant="outline" disabled={save.isPending} onClick={onClose}>Đóng</Button>
      </section>
    </div>
  );
}
