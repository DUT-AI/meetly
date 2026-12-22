'use client';

import { format, formatDistanceToNow } from 'date-fns';
import { vi } from 'date-fns/locale';
import { Activity, AtSign, Edit2, History, Loader2, MessageSquare, MoreVertical, Paperclip, Send, Trash2, X } from 'lucide-react';
import React, { useMemo, useRef, useState } from 'react';

import { DottedSeparator } from '@/components/dotted-separator';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import { type CommentMentionOption, RichTextCommentEditor } from '@/components/ui/rich-text-comment-editor';
import { RichTextViewer, isRichTextEmpty, normalizeRichTextContent } from '@/components/ui/rich-text-editor';
import { CommentAttachments } from '@/features/assets';
import { useUploadAsset } from '@/features/assets/api/use-upload-asset';
import { formatFileSize } from '@/features/assets/components/asset-icon';
import { DocumentBadgeIcon } from '@/features/assets/components/document-badge-icon';
import { useCurrent } from '@/features/auth/api/use-current';
import { useGetMembers } from '@/features/members/api/use-get-members';
import type { Member } from '@/features/members/types';
import { useCreateTaskComment } from '@/features/tasks/api/use-create-task-comment';
import { useDeleteTaskComment } from '@/features/tasks/api/use-delete-task-comment';
import { useGetTaskActivities } from '@/features/tasks/api/use-get-task-activities';
import { useGetTaskComments } from '@/features/tasks/api/use-get-task-comments';
import { useUpdateTaskComment } from '@/features/tasks/api/use-update-task-comment';
import { type TaskActivity, type TaskComment, TaskPriority, TaskStatus } from '@/features/tasks/types';
import { useConfirm } from '@/hooks/use-confirm';
import { cn } from '@/lib/utils';

interface TaskCommentsProps {
  taskId: string;
  workspaceId: string;
}

const HTML_TAG_REGEX = /<\/?[a-z][\s\S]*>/i;

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function escapeHtmlAttr(value: string): string {
  return value.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function formatCommentForViewer(content: string, members: Member[]): string {
  if (!content) return '';
  if (HTML_TAG_REGEX.test(content.trim())) {
    return content;
  }

  let html = normalizeRichTextContent(content);
  const sortedMembers = [...members].filter((m) => Boolean(m.name)).sort((a, b) => b.name.length - a.name.length);
  if (sortedMembers.length === 0) return html;

  const pattern = sortedMembers.map((m) => `@${escapeRegex(m.name)}`).join('|');
  const regex = new RegExp(`(${pattern})`, 'g');

  html = html.replace(regex, (matched) => {
    const name = matched.slice(1);
    const member = sortedMembers.find((m) => m.name === name);
    const safeId = escapeHtmlAttr(member?.userId || member?.id || name);
    const safeLabel = escapeHtmlAttr(name);
    return `<span data-type="mention" data-id="${safeId}" data-label="${safeLabel}">@${safeLabel}</span>`;
  });

  return html;
}

export const TaskComments = ({ taskId, workspaceId }: TaskCommentsProps) => {
  const { data: currentUser } = useCurrent();
  const { data: membersData } = useGetMembers({ workspaceId });
  const members = useMemo(() => membersData?.documents || [], [membersData?.documents]);

  const mentionOptions: CommentMentionOption[] = useMemo(
    () =>
      members.map((m) => ({
        id: m.userId || m.id,
        label: m.name,
        subtitle: m.email,
        avatarUrl: m.avatar_url || m.avatarUrl,
      })),
    [members],
  );

  const { data: comments, isLoading: isLoadingComments } = useGetTaskComments({ taskId });
  const { data: activities, isLoading: isLoadingActivities } = useGetTaskActivities({ taskId });
  const { mutateAsync: createCommentAsync, isPending: isCreating } = useCreateTaskComment({ taskId });
  const { mutate: updateComment, isPending: isUpdating } = useUpdateTaskComment({ taskId });
  const { mutate: deleteComment } = useDeleteTaskComment({ taskId });

  const [ConfirmDialog, confirmDelete] = useConfirm('Xóa bình luận', 'Bạn có chắc chắn muốn xóa bình luận này không?', 'destructive');

  const [activeTab, setActiveTab] = useState<'all' | 'comments' | 'activities'>('all');
  const [content, setContent] = useState('');
  const [editingCommentId, setEditingCommentId] = useState<string | null>(null);
  const [editingContent, setEditingContent] = useState('');
  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [isUploadingAttachments, setIsUploadingAttachments] = useState(false);
  const [isDragOverComment, setIsDragOverComment] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const { mutateAsync: uploadAsset } = useUploadAsset();

  const addFiles = (files: FileList | File[] | null) => {
    if (!files || files.length === 0) return;
    const newFiles = Array.from(files).map((file) => {
      // If it's a generic screenshot from clipboard (e.g. image.png, blob), assign a descriptive timestamped name
      if (file.name === 'image.png' || file.name === 'blob' || !file.name) {
        const now = new Date();
        const pad = (n: number) => n.toString().padStart(2, '0');
        const timestamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
        const ext = file.type.split('/')[1]?.replace('jpeg', 'jpg') || 'png';
        return new File([file], `screenshot_${timestamp}.${ext}`, {
          type: file.type || 'image/png',
        });
      }
      return file;
    });

    setPendingFiles((prev) => [...prev, ...newFiles]);
  };

  const removePendingFile = (index: number) => {
    setPendingFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const extractMentionedUserIds = (htmlOrText: string): string[] => {
    const mentionedIds = new Set<string>();

    // 1. Extract from TipTap mention nodes (<span data-type="mention" data-id="...">)
    const mentionTagRegex = /<span\b[^>]*data-type="mention"[^>]*>/g;
    let tagMatch: RegExpExecArray | null;
    while ((tagMatch = mentionTagRegex.exec(htmlOrText)) !== null) {
      const idMatch = tagMatch[0].match(/data-id="([^"]+)"/);
      if (idMatch?.[1]) {
        mentionedIds.add(idMatch[1]);
      }
    }

    // 2. Fallback: match plain @MemberName mentions
    const plainText = htmlOrText.replace(/<[^>]+>/g, ' ');
    for (const m of members) {
      if (m.name && plainText.includes(`@${m.name}`)) {
        mentionedIds.add(m.userId);
      }
    }

    return Array.from(mentionedIds);
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const hasText = !isRichTextEmpty(content);
    const clean = hasText ? content : pendingFiles.length > 0 ? '<p>Đã đính kèm tệp</p>' : '';
    if (!clean && pendingFiles.length === 0) return;

    const mentions = extractMentionedUserIds(clean);
    const filesToUpload = [...pendingFiles];

    try {
      setIsUploadingAttachments(true);
      const newComment = await createCommentAsync({ content: clean, mentions });

      if (newComment && newComment.id && filesToUpload.length > 0) {
        for (const file of filesToUpload) {
          try {
            await uploadAsset({
              workspaceId,
              entityType: 'TASK_COMMENT',
              entityId: newComment.id,
              file,
            });
          } catch (uploadErr) {
            console.error('Failed to upload comment attachment:', uploadErr);
          }
        }
      }

      setContent('');
      setPendingFiles([]);
    } catch (err) {
      console.error('Failed to create comment:', err);
    } finally {
      setIsUploadingAttachments(false);
    }
  };

  const handleStartEdit = (comment: TaskComment) => {
    setEditingCommentId(comment.id);
    setEditingContent(formatCommentForViewer(comment.content, members));
  };

  const handleSaveEdit = (commentId: string) => {
    if (isRichTextEmpty(editingContent)) return;

    const mentions = extractMentionedUserIds(editingContent);

    updateComment(
      {
        commentId,
        data: { content: editingContent, mentions },
      },
      {
        onSuccess: () => {
          setEditingCommentId(null);
        },
      },
    );
  };

  const handleDelete = async (commentId: string) => {
    const ok = await confirmDelete();
    if (!ok) return;

    deleteComment({ commentId });
  };

  const timelineItems = useMemo(() => {
    const items: Array<
      | { kind: 'comment'; id: string; createdAt: string; comment: TaskComment }
      | { kind: 'activity'; id: string; createdAt: string; activity: TaskActivity }
    > = [];

    if (activeTab === 'all' || activeTab === 'comments') {
      (comments ?? []).forEach((comment) => {
        items.push({ kind: 'comment', id: `c-${comment.id}`, createdAt: comment.createdAt, comment });
      });
    }

    if (activeTab === 'all' || activeTab === 'activities') {
      (activities ?? []).forEach((activity) => {
        items.push({ kind: 'activity', id: `a-${activity.id}`, createdAt: activity.createdAt, activity });
      });
    }

    return items.sort((a, b) => new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime());
  }, [activeTab, activities, comments]);

  const isLoading = isLoadingComments || isLoadingActivities;
  const canSubmit = !isCreating && !isUploadingAttachments && (!isRichTextEmpty(content) || pendingFiles.length > 0);

  return (
    <>
      <ConfirmDialog />
      <div className="space-y-4 rounded-lg border bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="size-5 text-neutral-600" />
            <h3 className="text-base font-semibold">Hoạt động & Bình luận</h3>
          </div>

          <div className="inline-flex items-center rounded-lg border border-neutral-200/80 bg-neutral-50 p-0.5 text-xs">
            {(
              [
                { key: 'all', label: 'Tất cả', count: (comments?.length || 0) + (activities?.length || 0) },
                { key: 'comments', label: 'Bình luận', count: comments?.length || 0 },
                { key: 'activities', label: 'Lịch sử', count: activities?.length || 0 },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setActiveTab(tab.key)}
                className={cn(
                  'inline-flex cursor-pointer items-center gap-1 rounded-md px-2.5 py-1 font-medium transition',
                  activeTab === tab.key ? 'bg-white text-neutral-900 shadow-2xs' : 'text-neutral-500 hover:text-neutral-800',
                )}
              >
                <span>{tab.label}</span>
                <span className="text-[10px] text-neutral-400">{tab.count}</span>
              </button>
            ))}
          </div>
        </div>

        <DottedSeparator />

        {/* Input box */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragOverComment(true);
          }}
          onDragLeave={() => setIsDragOverComment(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragOverComment(false);
            addFiles(e.dataTransfer.files);
          }}
          className={cn(
            'relative flex flex-col gap-2 rounded-lg transition-colors',
            isDragOverComment && 'rounded-lg border border-dashed border-primary bg-primary/5 p-1',
          )}
        >
          <RichTextCommentEditor
            value={content}
            onChange={setContent}
            mentionOptions={mentionOptions}
            onPasteFiles={addFiles}
            onSubmit={handleSubmit}
            placeholder="Viết bình luận... Gõ @ để nhắc tên, dán ảnh (Ctrl+V) hoặc đính kèm tệp"
            minHeightClassName="min-h-[85px]"
            disabled={isCreating || isUploadingAttachments}
          />

          {/* Pending files preview bar */}
          {pendingFiles.length > 0 && (
            <div className="flex flex-wrap gap-2 rounded-lg border border-neutral-200/80 bg-neutral-50/70 p-2">
              {pendingFiles.map((file, idx) => {
                const isImage = file.type.startsWith('image/');
                return (
                  <div
                    key={`${file.name}-${idx}`}
                    className="group relative flex items-center gap-2 rounded-md border border-neutral-200 bg-white px-2 py-1 text-xs shadow-2xs"
                  >
                    {isImage ? (
                      <img src={URL.createObjectURL(file)} alt={file.name} className="size-7 rounded object-cover" />
                    ) : (
                      <DocumentBadgeIcon extension={file.name.split('.').pop() || ''} className="-mx-2 scale-60" />
                    )}
                    <div className="flex min-w-0 max-w-[140px] flex-col">
                      <span className="truncate text-[11px] font-medium text-neutral-800" title={file.name}>
                        {file.name}
                      </span>
                      <span className="text-[9px] text-neutral-400">{formatFileSize(file.size)}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => removePendingFile(idx)}
                      className="ml-1 cursor-pointer rounded-full p-0.5 text-neutral-400 hover:bg-neutral-100 hover:text-neutral-700"
                      title="Bỏ tệp"
                    >
                      <X className="size-3" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              {/* Hidden file input */}
              <input
                ref={fileInputRef}
                type="file"
                multiple
                className="hidden"
                onChange={(e) => {
                  addFiles(e.target.files);
                  if (fileInputRef.current) fileInputRef.current.value = '';
                }}
              />

              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => fileInputRef.current?.click()}
                disabled={isCreating || isUploadingAttachments}
                className="h-7 gap-1 border border-neutral-200/60 px-2 text-xs text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900"
              >
                <Paperclip className="size-3.5" />
                <span>Đính kèm tệp</span>
              </Button>

              <span className="hidden text-xs text-neutral-300 sm:inline">|</span>

              <p className="hidden items-center gap-1 text-[11px] text-muted-foreground sm:flex">
                <AtSign className="size-3 text-muted-foreground" /> Gõ <kbd className="rounded border bg-neutral-100 px-1 py-0.5">@</kbd> để
                mention
              </p>
            </div>

            <Button type="button" onClick={() => handleSubmit()} disabled={!canSubmit} size="sm" className="gap-x-1.5">
              {isCreating || isUploadingAttachments ? (
                <>
                  <Loader2 className="size-4 animate-spin" />
                  <span>{isUploadingAttachments ? 'Đang tải tệp...' : 'Đang gửi...'}</span>
                </>
              ) : (
                <>
                  <Send className="size-3.5" />
                  <span>Bình luận</span>
                </>
              )}
            </Button>
          </div>
        </div>

        <DottedSeparator />

        {/* Unified Timeline: Comments + Activity History */}
        <div className="space-y-3.5 pt-1">
          {isLoading ? (
            <div className="flex items-center justify-center p-6 text-muted-foreground">
              <Loader2 className="size-5 animate-spin" />
            </div>
          ) : timelineItems.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-6 text-center text-muted-foreground">
              {activeTab === 'activities' ? (
                <>
                  <History className="mb-1 size-8 stroke-1 text-neutral-400" />
                  <p className="text-sm font-medium">Chưa có lịch sử thay đổi nào</p>
                </>
              ) : (
                <>
                  <MessageSquare className="mb-1 size-8 stroke-1 text-neutral-400" />
                  <p className="text-sm font-medium">Chưa có hoạt động hay bình luận nào</p>
                  <p className="text-xs">Hãy bắt đầu cuộc thảo luận cho công việc này.</p>
                </>
              )}
            </div>
          ) : (
            timelineItems.map((entry) => {
              if (entry.kind === 'activity') {
                const { activity } = entry;
                const actorName = activity.actor?.name || 'Thành viên';
                const actorAvatar = activity.actor?.avatarUrl || activity.actor?.avatar_url;
                return (
                  <div key={entry.id} className="flex items-start gap-2.5 px-1 py-0.5 text-xs text-neutral-600">
                    <Avatar className="mt-0.5 size-6 shrink-0">
                      <AvatarImage src={actorAvatar || undefined} />
                      <AvatarFallback className="bg-neutral-100 text-[10px] font-semibold text-neutral-600">
                        {actorName.slice(0, 2).toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                    <div className="min-w-0 flex-1 leading-relaxed">
                      <span className="font-semibold text-neutral-800">{actorName}</span> <span>{describeTaskActivity(activity)}</span>
                      <span className="ml-2 text-[11px] text-muted-foreground">
                        {formatDistanceToNow(new Date(activity.createdAt), {
                          addSuffix: true,
                          locale: vi,
                        })}
                      </span>
                    </div>
                  </div>
                );
              }

              const { comment } = entry;
              const isAuthor = Boolean(
                currentUser?.id &&
                (String(currentUser.id) === String(comment.user?.id) || String(currentUser.id) === String(comment.userId)),
              );
              const isEditing = editingCommentId === comment.id;
              const authorName = comment.user?.name || comment.userName || 'User';
              const authorAvatar = comment.user?.avatarUrl || comment.user?.avatar_url || comment.userAvatarUrl;

              return (
                <div key={entry.id} className="group flex gap-3 text-sm">
                  <Avatar className="size-8 shrink-0">
                    <AvatarImage src={authorAvatar || undefined} />
                    <AvatarFallback className="bg-neutral-200 text-xs font-semibold">{authorName.slice(0, 2).toUpperCase()}</AvatarFallback>
                  </Avatar>

                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center justify-between">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="text-xs font-semibold text-neutral-800">{authorName}</span>
                        <span className="text-[11px] text-muted-foreground">
                          {formatDistanceToNow(new Date(comment.createdAt), {
                            addSuffix: true,
                            locale: vi,
                          })}
                        </span>
                      </div>

                      {isAuthor && !isEditing && (
                        <DropdownMenu modal={false}>
                          <DropdownMenuTrigger asChild>
                            <Button variant="ghost" size="icon" className="size-6 opacity-0 transition group-hover:opacity-100">
                              <MoreVertical className="size-3.5" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end" className="w-32">
                            <DropdownMenuItem onClick={() => handleStartEdit(comment)} className="cursor-pointer gap-2 text-xs">
                              <Edit2 className="size-3" /> Chỉnh sửa
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              onClick={() => handleDelete(comment.id)}
                              className="cursor-pointer gap-2 text-xs text-destructive focus:text-destructive"
                            >
                              <Trash2 className="size-3" /> Xóa
                            </DropdownMenuItem>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      )}
                    </div>

                    {isEditing ? (
                      <div className="space-y-2 pt-1">
                        <RichTextCommentEditor
                          value={editingContent}
                          onChange={setEditingContent}
                          mentionOptions={mentionOptions}
                          onSubmit={() => handleSaveEdit(comment.id)}
                          minHeightClassName="min-h-[65px]"
                          autoFocus
                          disabled={isUpdating}
                        />
                        <div className="flex items-center justify-end gap-1">
                          <Button type="button" variant="secondary" size="xs" onClick={() => setEditingCommentId(null)}>
                            <X className="mr-1 size-3" /> Hủy
                          </Button>
                          <Button
                            type="button"
                            size="xs"
                            disabled={isUpdating || isRichTextEmpty(editingContent)}
                            onClick={() => handleSaveEdit(comment.id)}
                          >
                            Lưu
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <div className="flex flex-col gap-1">
                        <div className="rounded-lg border border-neutral-100 bg-neutral-50 p-2.5 text-xs leading-relaxed text-neutral-800">
                          <RichTextViewer content={formatCommentForViewer(comment.content, members)} />
                        </div>

                        {/* Attached files and images for this comment */}
                        <CommentAttachments workspaceId={workspaceId} commentId={comment.id} canDelete={isAuthor} />
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </>
  );
};

const STATUS_LABELS: Record<string, string> = {
  [TaskStatus.BACKLOG]: 'Backlog',
  [TaskStatus.TODO]: 'Todo',
  [TaskStatus.IN_PROGRESS]: 'In Progress',
  [TaskStatus.IN_REVIEW]: 'In Review',
  [TaskStatus.DONE]: 'Done',
};

const PRIORITY_LABELS: Record<string, string> = {
  [TaskPriority.URGENT]: 'Khẩn cấp',
  [TaskPriority.HIGH]: 'Cao',
  [TaskPriority.MEDIUM]: 'Trung bình',
  [TaskPriority.LOW]: 'Thấp',
};

function parseJsonList(value?: string | null): string[] {
  if (!value) return [];
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [value];
  }
}

function formatActivityDate(value?: string | null, withTime = false): string | null {
  if (!value) return null;
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return format(parsed, withTime ? 'dd/MM/yyyy HH:mm' : 'dd/MM/yyyy');
}

function describeTaskActivity(activity: TaskActivity): string {
  const { field, oldValue, newValue } = activity;

  if (field === 'created') {
    return 'đã tạo công việc';
  }
  if (field === 'name') {
    return `đã đổi tên thành "${newValue ?? ''}"`;
  }
  if (field === 'status') {
    const from = oldValue ? STATUS_LABELS[oldValue] || oldValue : null;
    const to = newValue ? STATUS_LABELS[newValue] || newValue : '';
    return from ? `đã chuyển trạng thái từ ${from} sang ${to}` : `đã đặt trạng thái thành ${to}`;
  }
  if (field === 'priority') {
    const from = oldValue ? PRIORITY_LABELS[oldValue] || oldValue : null;
    const to = newValue ? PRIORITY_LABELS[newValue] || newValue : '';
    return from ? `đã đổi độ ưu tiên từ ${from} sang ${to}` : `đã đặt độ ưu tiên thành ${to}`;
  }
  if (field === 'assignee_ids') {
    const nextNames = parseJsonList(newValue);
    return nextNames.length > 0 ? `đã cập nhật người thực hiện: ${nextNames.join(', ')}` : 'đã gỡ toàn bộ người thực hiện';
  }
  if (field === 'start_date') {
    const formatted = formatActivityDate(newValue, false);
    return formatted ? `đã đặt ngày bắt đầu là ${formatted}` : 'đã xóa ngày bắt đầu';
  }
  if (field === 'due_date') {
    const formatted = formatActivityDate(newValue, true);
    return formatted ? `đã đặt hạn chót là ${formatted}` : 'đã xóa hạn chót';
  }
  if (field === 'labels') {
    const nextLabels = parseJsonList(newValue);
    return nextLabels.length > 0 ? `đã cập nhật nhãn: ${nextLabels.join(', ')}` : 'đã xóa toàn bộ nhãn';
  }
  if (field === 'archived_at') {
    return newValue ? 'đã lưu trữ công việc' : 'đã khôi phục công việc từ lưu trữ';
  }
  if (field === 'description') {
    return 'đã cập nhật mô tả công việc';
  }
  if (field === 'attachment_added') {
    return `đã đính kèm tệp "${newValue ?? ''}"`;
  }
  if (field === 'attachment_removed') {
    return `đã xóa tệp đính kèm "${oldValue ?? ''}"`;
  }
  return `đã cập nhật ${field}`;
}
