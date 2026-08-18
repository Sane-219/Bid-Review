// 上传面板：文档类型选择 + 上传 + 任务触发反馈（T023，FR-002）。
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { ErrorMessage, KIND_LABEL } from "../../components/shared";
import { api } from "../../services/api";
import type { DocumentKind } from "../../types/api";

const KINDS: DocumentKind[] = ["tender", "qualification", "historical"];

export default function UploadPanel({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<DocumentKind>("tender");
  const [pickedName, setPickedName] = useState("");
  const [notice, setNotice] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadDocument(projectId, kind, file),
    onSuccess: (_resp, file) => {
      setPickedName("");
      setNotice(`「${file.name}」已上传并进入 OCR 识别队列`);
      if (fileRef.current) fileRef.current.value = "";
      void queryClient.invalidateQueries({ queryKey: ["tasks", projectId] });
    },
  });

  return (
    <div className="card">
      <h3 className="card-title">上传文档</h3>
      <div className="form-row">
        <select
          className="input"
          value={kind}
          onChange={(e) => setKind(e.target.value as DocumentKind)}
        >
          {KINDS.map((k) => (
            <option key={k} value={k}>
              {KIND_LABEL[k]}
            </option>
          ))}
        </select>
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.tiff,.bmp"
          onChange={(e) => {
            const file = e.target.files?.[0];
            setPickedName(file ? file.name : "");
          }}
        />
        <button
          className="btn btn-primary"
          disabled={!pickedName || upload.isPending}
          onClick={() => {
            const file = fileRef.current?.files?.[0];
            if (file) upload.mutate(file);
          }}
        >
          {upload.isPending ? "上传中…" : "上传并识别"}
        </button>
      </div>
      {upload.isError && <ErrorMessage error={upload.error} />}
      {notice && !upload.isError && <p className="muted">{notice}</p>}
      <p className="muted">支持 PDF 与扫描件图片；重复文件（sha256 相同）将被拒绝。</p>
    </div>
  );
}
