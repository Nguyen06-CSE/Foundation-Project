// frontend/digital-library/src/services/groupService.ts

import api from "@/services/api";
import type { Document, Folder, PaginatedDocuments, DocumentQueryParams } from "@/types/document";
import type {
  GroupListItem,
  PermissionLevel,
  Workspace,
  WorkspaceInvitation,
  WorkspaceMember,
} from "@/types/group";

export interface BulkInvitePayload {
  identifier?: string;
  identifiers?: string[];
  class_ids?: number[];
  faculty_ids?: number[];
  student_code_patterns?: string[];
  message?: string;
}

export const groupService = {
  getAll: () => api.get<GroupListItem[]>("/groups/").then((r) => r.data),

  create: (payload: {
    name: string;
    description?: string;
    default_member_permission: PermissionLevel;
  }) => api.post<Workspace>("/groups/", payload).then((r) => r.data),

  getById: (id: number) => api.get<Workspace>(`/groups/${id}`).then((r) => r.data),

  update: (id: number, payload: { name?: string; description?: string }) =>
    api.patch<Workspace>(`/groups/${id}`, payload).then((r) => r.data),

  cancelDissolution: (id: number) => api.post(`/groups/${id}/cancel-dissolution`),
  restoreSelected: (id: number, document_ids: number[]) =>
    api.post(`/groups/${id}/trash/restore`, { document_ids }),
  purgeSelected: (id: number, document_ids: number[]) =>
    api.post(`/groups/${id}/trash/purge`, { document_ids }),

  dissolve: (id: number) => api.delete(`/groups/${id}`),

  getUploaders: (id: number) =>
    api.get<Pick<WorkspaceMember, "user_id" | "username" | "full_name">[]>(`/groups/${id}/uploaders`).then(r => r.data),

  getDocuments: (id: number, params?: DocumentQueryParams, signal?: AbortSignal) =>
    api.get<PaginatedDocuments>(`/groups/${id}/documents/`, { params, signal }).then((r) => r.data),

  uploadDocument: (id: number, formData: FormData) =>
    api.post<Document>(`/groups/${id}/documents/upload`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    }).then((r) => r.data),

  uploadBatchDocuments: (groupId: number, formData: FormData) =>
    api.post<Document>(`/groups/${groupId}/documents/upload-batch`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then(r => r.data),

  getBundleChildren: (groupId: number, bundleId: number) =>
    api.get<Document[]>(`/groups/${groupId}/documents/${bundleId}/children`)
      .then(r => r.data),

  shareDocuments: (id: number, documentIds: number[]) =>
    api.post(`/groups/${id}/share/documents`, { document_ids: documentIds }).then((r) => r.data),

  shareFolder: (id: number, folderId: number) =>
    api.post(`/groups/${id}/share/folder`, { folder_id: folderId }).then((r) => r.data),

  saveToPersonal: (groupId: number, docId: number) =>
    api.post<Document>(`/groups/${groupId}/documents/${docId}/save-to-personal`).then((r) => r.data),

  deleteDocument: (groupId: number, docId: number) =>
    api.delete(`/groups/${groupId}/documents/${docId}`),

  getMembers: (id: number) =>
    api.get<WorkspaceMember[]>(`/groups/${id}/members/`).then((r) => r.data),

  updateMemberPermission: (groupId: number, userId: number, permission: PermissionLevel) =>
    api.patch(`/groups/${groupId}/members/${userId}`, { permission_level: permission }),

  removeMember: (groupId: number, userId: number) =>
    api.delete(`/groups/${groupId}/members/${userId}`),

  transferOwner: (groupId: number, newOwnerId: number) =>
    api.post(`/groups/${groupId}/members/transfer-owner`, { new_owner_id: newOwnerId }),

  leave: (groupId: number) => api.post(`/groups/${groupId}/leave`),

  // Mời 1 người
  invite: (groupId: number, payload: { identifier: string; message?: string }) =>
    api.post(`/groups/${groupId}/invitations/`, {
      identifier: payload.identifier,
      class_ids: [],
      faculty_ids: [],
      student_code_patterns: [],
      message: payload.message || "",
    }).then((r) => r.data),

  // Mời danh sách (Xử lý tách mảng identifiers thành từng request song song phù hợp với Backend)
  inviteBulk: async (groupId: number, payload: BulkInvitePayload) => {
    const targetIdentifiers: string[] = [];

    if (payload.identifiers && payload.identifiers.length > 0) {
      targetIdentifiers.push(...payload.identifiers);
    }
    if (payload.identifier && !targetIdentifiers.includes(payload.identifier)) {
      targetIdentifiers.push(payload.identifier);
    }

    // Nếu có danh sách người nhận, tự động tách thành các request gửi song song
    if (targetIdentifiers.length > 0) {
      const requests = targetIdentifiers.map((id) =>
        api.post(`/groups/${groupId}/invitations/`, {
          identifier: id,
          class_ids: payload.class_ids || [],
          faculty_ids: payload.faculty_ids || [],
          student_code_patterns: payload.student_code_patterns || [],
          message: payload.message || "",
        }).then((r) => r.data)
      );
      return Promise.all(requests);
    }

    // Trường hợp gửi theo lớp/khoa mà không truyền identifier cá nhân
    return api.post(`/groups/${groupId}/invitations/`, {
      identifier: "",
      class_ids: payload.class_ids || [],
      faculty_ids: payload.faculty_ids || [],
      student_code_patterns: payload.student_code_patterns || [],
      message: payload.message || "",
    }).then((r) => r.data);
  },

  getInvitationsSent: (groupId: number) =>
    api.get<WorkspaceInvitation[]>(`/groups/${groupId}/invitations/`).then((r) => r.data),

  cancelInvitation: (groupId: number, invId: number) =>
    api.delete(`/groups/${groupId}/invitations/${invId}`),

  getMyInvitations: () =>
    api.get<WorkspaceInvitation[]>("/invitations/").then((r) => r.data),

  acceptInvitation: (id: number) => api.post(`/invitations/${id}/accept`),

  rejectInvitation: (id: number) => api.post(`/invitations/${id}/reject`),

  getFolders: (groupId: number) =>
    api.get<Folder[]>(`/groups/${groupId}/folders/`).then((r) => r.data),

  createFolder: (groupId: number, payload: { name: string; color?: string; tag_ids?: number[] }) =>
    api.post<Folder>(`/groups/${groupId}/folders/`, payload).then((r) => r.data),

  getTrash: (groupId: number) =>
    api.get<Document[]>(`/groups/${groupId}/trash/`).then((r) => r.data),

  restoreFromTrash: (groupId: number, docId: number) =>
    api.post(`/groups/${groupId}/trash/${docId}/restore`),

  permanentDeleteFromTrash: (groupId: number, docId: number) =>
    api.delete(`/groups/${groupId}/trash/${docId}/purge`),

  emptyTrash: (groupId: number) =>
    api.delete(`/groups/${groupId}/trash/empty`),

  addTagsToGroup: (groupId: number, tagIds: number[]) =>
    api.post(`/workspaces/${groupId}/tags/bulk`, { tag_ids: tagIds }).then((r) => r.data),

  getDocumentById: (groupId: number, docId: number, fromSearch = false) =>
    api.get<Document>(`/groups/${groupId}/documents/${docId}`, { params: { from_search: fromSearch } }).then((r) => r.data),

  updateDocument: (groupId: number, docId: number, payload: Partial<Document>) =>
    api.patch<Document>(`/groups/${groupId}/documents/${docId}`, payload).then((r) => r.data),

  updateTags: (groupId: number, docId: number, tagIds: number[]) =>
    api.patch<Document>(`/groups/${groupId}/documents/${docId}/tags`, { tag_ids: tagIds }).then((r) => r.data),

  removeTag: (groupId: number, docId: number, tagId: number) =>
    api.delete<Document>(`/groups/${groupId}/documents/${docId}/tags/${tagId}`).then((r) => r.data),

  updateThumbnailPage: (groupId: number, docId: number, pageNumber: number) => {
    const formData = new FormData();
    formData.append("page_number", pageNumber.toString());
    return api.post<Document>(`/groups/${groupId}/documents/${docId}/thumbnail`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    }).then((r) => r.data);
  },

  async getWorkspaceTags(groupId: number | string): Promise<any[]> {
    const response = await api.get(`/groups/${groupId}/tags/`);
    return response.data;
  },

  previewInviteCount: (groupId: number, payload: BulkInvitePayload) =>
    api.post<{ count: number }>(`/groups/${groupId}/invitations/preview-count`, payload).then((r) => r.data),
};
