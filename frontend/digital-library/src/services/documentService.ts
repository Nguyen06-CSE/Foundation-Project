// frontend/digital-library/src/services/documentService.ts

import api from '@/services/api'
import type { PaginatedDocuments, Document, DocumentQueryParams } from '@/types/document'

export const createDocumentService = (getBaseUrl: (groupId?: number | string) => string) => ({
  getAll: (params?: DocumentQueryParams, groupId?: number | string, signal?: AbortSignal) =>
    api.get<PaginatedDocuments>(`${getBaseUrl(groupId)}/`, { params, signal })
      .then(r => r.data),

  getFileTypes: async (groupId?: number | string): Promise<string[]> => {
    const response = await api.get<string[]>(`${getBaseUrl(groupId)}/file-types`)
    return response.data
  },

  getById: (id: number, groupId?: number | string, fromSearch = false) =>
    api.get<Document>(`${getBaseUrl(groupId)}/${id}`, { params: { from_search: fromSearch } })
      .then(r => r.data),

  // ✅ Bỏ header thủ công — Axios tự thêm boundary
  upload: (formData: FormData, groupId?: number | string) =>
    api.post<Document>(`${getBaseUrl(groupId)}/upload`, formData)
      .then(r => r.data),

  uploadBatch: (formData: FormData, groupId?: number | string) =>
    api.post<Document>(`${getBaseUrl(groupId)}/upload-batch`, formData)
      .then(r => r.data),

  getBundleChildren: (bundleId: number, groupId?: number | string) =>
    api.get<Document[]>(`${getBaseUrl(groupId)}/${bundleId}/children`)
      .then(r => r.data),

  /** Phase 4.1 — Thêm file mới vào bundle */
  addFilesToBundle: (bundleId: number, formData: FormData, groupId?: number | string) =>
    api.post<Document[]>(`${getBaseUrl(groupId)}/${bundleId}/add-files`, formData)
      .then(r => r.data),

  /** Phase 4.1b — Gán tài liệu cá nhân sẵn có vào bundle */
  addFromPersonal: (bundleId: number, documentIds: number[]) =>
    api.post<{ added_count: number }>(`/documents/${bundleId}/add-from-personal`, {
      document_ids: documentIds,
    }).then(r => r.data),

  /** Phase 5 — Tải bundle dưới dạng ZIP */
  downloadZip: async (bundleId: number) => {
    const { data } = await api.get<Blob>(`/documents/${bundleId}/download-zip`, { responseType: "blob" })
    const link = document.createElement("a")
    link.href = URL.createObjectURL(data)
    link.download = "goi_tai_lieu.zip"
    link.click()
    URL.revokeObjectURL(link.href)
  },

  /** Phase 6 — Tách tài liệu khỏi bundle (giữ lại trong kho cá nhân) */
  removeFromBundle: (docId: number) =>
    api.post<{ success: boolean }>(`/documents/${docId}/remove-from-bundle`)
      .then(r => r.data),

  update: (id: number, payload: Partial<Document>, groupId?: number | string) =>
    api.patch<Document>(`${getBaseUrl(groupId)}/${id}`, payload)
      .then(r => r.data),

  // ✅ FIX CHÍNH: không set Content-Type thủ công
  updateThumbnailPage: (documentId: number, pageNumber: number, groupId?: number | string) => {
    const formData = new FormData()
    formData.append('page_number', pageNumber.toString())

    return api.post<Document>(`${getBaseUrl(groupId)}/${documentId}/thumbnail`, formData)
      .then(r => r.data)
  },

  updateTags: (
    documentId: number,
    tagIds: number[],
    groupId?: number | string
  ) =>
    api.patch<Document>(
      `${getBaseUrl(groupId)}/${documentId}/tags`,
      { tag_ids: tagIds }
    ).then(r => r.data),

  // XÓA MỘT TAG KHỎI DOCUMENT
  removeTag: (
    documentId: number,
    tagId: number,
    groupId?: number | string
  ) =>
    api.delete<Document>(`${getBaseUrl(groupId)}/${documentId}/tags/${tagId}`)
      .then(r => r.data),

  delete: (id: number, groupId?: number | string) =>
    api.delete(`${getBaseUrl(groupId)}/${id}`),

  bulkDelete: (documentIds: number[], groupId?: number | string) =>
    api.post<{ deleted_count: number; skipped_ids: number[] }>(
      `${getBaseUrl(groupId)}/bulk-delete`,
      { document_ids: documentIds }
    ).then(r => r.data),

  bulkDownloadZip: async (documentIds: number[], groupId?: number | string) => {
    const response = await api.post(
      `${getBaseUrl(groupId)}/bulk-download`,
      { document_ids: documentIds },
      { responseType: 'blob' }
    )
    const blob = new Blob([response.data], { type: 'application/zip' })
    const url = window.URL.createObjectURL(blob)
    const link = window.document.createElement('a')
    link.href = url
    link.download = `tai_lieu_${documentIds.length}_files.zip`
    window.document.body.appendChild(link)
    link.click()
    window.document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  },

  restoreOne: (docId: number) =>
    api.post(`/trash/${docId}/restore`).then(r => r.data),
})

export const documentService = createDocumentService(() => '/documents')

export const groupDocumentService = {
  ...createDocumentService((groupId) => `/groups/${groupId}/documents`),
  saveToPersonal: (groupId: number | string, documentId: number) =>
    api.post(`/groups/${groupId}/documents/${documentId}/save-to-personal`)
      .then(r => r.data),
  attachTag: (groupId: number | string, documentId: number, tagId: number) =>
    api.post(`/groups/${groupId}/documents/${documentId}/tags`, { tag_id: tagId })
      .then(r => r.data),
  detachTag: (groupId: number | string, documentId: number, tagId: number) =>
    api.delete(`/groups/${groupId}/documents/${documentId}/tags/${tagId}`)
      .then(r => r.data),
}
