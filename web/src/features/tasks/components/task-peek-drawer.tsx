'use client';

import { Archive, ArchiveRestore, Check, ExternalLink, Link2, Loader2, Maximize2, Pencil, Trash2, X } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { RichTextEditor, RichTextViewer } from '@/components/ui/rich-text-editor';
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet';
import { AssetAttachmentSection } from '@/features/assets';
import { ProjectAvatar } from '@/features/projects/components/project-avatar';
import { useDeleteTask } from '@/features/tasks/api/use-delete-task';
import { useGetTask } from '@/features/tasks/api/use-get-task';
import { useUpdateTask } from '@/features/tasks/api/use-update-task';
import { TaskComments } from '@/features/tasks/components/task-comments';
import {
  TaskAssigneePicker,
  TaskDueDatePicker,
  TaskKeyBadge,
  TaskLabelsPicker,
  TaskPriorityPicker,
  TaskStartDatePicker,
  TaskStatusPicker,
} from '@/features/tasks/components/task-property-pickers';
import { useTaskPeek } from '@/features/tasks/hooks/use-task-peek';
import { useConfirm } from '@/hooks/use-confirm';

export const TaskPeekDrawer = () => {
  const router = useRouter();
  const { taskId, close } = useTaskPeek();

  const isOpen = Boolean(taskId);
  const { data: task, isLoading, isError } = useGetTask({ taskId: taskId || '' });
  const { mutate: updateTask, isPending: isUpdating } = useUpdateTask();
  const { mutate: deleteTask, isPending: isDeleting } = useDeleteTask();

  const [ConfirmDeleteDialog, confirmDelete] = useConfirm(
    'Xóa công việc',
    'Hành động này không thể hoàn tác. Bạn có chắc chắn muốn xóa công việc này?',
    'destructive',
  );

  const [titleValue, setTitleValue] = useState('');
  const [isEditingDesc, setIsEditingDesc] = useState(false);
  const [descValue, setDescValue] = useState('');
  const [copiedLink, setCopiedLink] = useState(false);

  useEffect(() => {
    if (task) {
      setTitleValue(task.name || '');
      setDescValue(task.description || '');
      setIsEditingDesc(false);
    }
  }, [task?.id, task?.$id, task?.name, task?.description]); // eslint-disable-line react-hooks/exhaustive-deps

  const resolvedTaskId = task?.id || task?.$id || taskId || '';
  const resolvedWorkspaceId = task?.workspaceId || task?.workspace_id || '';
  const resolvedProjectId = task?.projectId || task?.project_id || '';
  const fullTaskUrl = resolvedWorkspaceId && resolvedTaskId ? `/workspaces/${resolvedWorkspaceId}/tasks/${resolvedTaskId}` : '';
  const isArchived = Boolean(task?.archivedAt || task?.archived_at);

  const handleToggleArchive = () => {
    if (!resolvedTaskId) return;
    updateTask({
      param: { taskId: resolvedTaskId },
      json: { archived: !isArchived },
    });
  };

  const handleSaveTitle = () => {
    if (!task) return;
    const trimmed = titleValue.trim();
    if (!trimmed) {
      setTitleValue(task.name);
      return;
    }
    if (trimmed === task.name) return;

    updateTask({
      param: { taskId: resolvedTaskId },
      json: { name: trimmed },
      silent: true,
    });
  };

  const handleSaveDesc = () => {
    if (!task) return;
    updateTask(
      {
        param: { taskId: resolvedTaskId },
        json: { description: descValue },
        silent: true,
      },
      {
        onSuccess: () => setIsEditingDesc(false),
      },
    );
  };

  const handleCopyLink = () => {
    if (!fullTaskUrl || typeof window === 'undefined') return;
    const absoluteUrl = `${window.location.origin}${fullTaskUrl}`;
    navigator.clipboard.writeText(absoluteUrl).then(() => {
      setCopiedLink(true);
      toast.success('Đã sao chép liên kết công việc.');
      setTimeout(() => setCopiedLink(false), 1800);
    });
  };

  const handleOpenFullPage = () => {
    if (!fullTaskUrl) return;
    close();
    router.push(fullTaskUrl);
  };

  const handleDelete = async () => {
    if (!resolvedTaskId) return;
    const ok = await confirmDelete();
    if (!ok) return;

    deleteTask(
      { param: { taskId: resolvedTaskId } },
      {
        onSuccess: () => {
          close();
        },
      },
    );
  };

  return (
    <>
      <ConfirmDeleteDialog />

      <Sheet
        open={isOpen}
        onOpenChange={(open) => {
          if (!open) close();
        }}
      >
        <SheetContent
          side="right"
          className="flex w-full flex-col gap-0 overflow-hidden p-0 sm:max-w-xl md:max-w-2xl lg:max-w-[740px] [&>button:last-child]:hidden"
        >
          <SheetTitle className="sr-only">{task?.name || 'Chi tiết công việc'}</SheetTitle>
          <SheetDescription className="sr-only">
            Xem nhanh và chỉnh sửa trực tiếp thuộc tính, mô tả và bình luận công việc.
          </SheetDescription>

          {/* Sticky Top Bar (Plane Peek Header style) */}
          <div className="flex shrink-0 items-center justify-between gap-2 border-b bg-white px-5 py-3">
            <div className="flex min-w-0 items-center gap-2">
              {task?.project ? (
                <Link
                  href={`/workspaces/${resolvedWorkspaceId}/projects/${resolvedProjectId}`}
                  onClick={() => close()}
                  className="inline-flex min-w-0 items-center gap-2 rounded-md px-1.5 py-1 text-xs font-medium text-neutral-600 transition hover:bg-neutral-100 hover:text-neutral-900"
                >
                  <ProjectAvatar
                    name={task.project.name}
                    image={task.project.imageUrl}
                    className="size-5 shrink-0"
                    fallbackClassName="text-[10px]"
                  />
                  <span className="truncate">{task.project.name}</span>
                </Link>
              ) : (
                <span className="text-xs font-medium text-muted-foreground">Chi tiết công việc</span>
              )}

              <TaskKeyBadge identifier={task?.identifier} />

              {isArchived && (
                <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                  <Archive className="size-3" />
                  Đã lưu trữ
                </span>
              )}

              {isUpdating && (
                <span className="inline-flex items-center gap-1 rounded-full bg-neutral-100 px-2 py-0.5 text-[11px] text-muted-foreground">
                  <Loader2 className="size-3 animate-spin" />
                  Đang lưu...
                </span>
              )}
            </div>

            <div className="flex shrink-0 items-center gap-1">
              {fullTaskUrl && (
                <>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="size-8 text-neutral-500 hover:text-neutral-900"
                    title="Sao chép liên kết"
                    onClick={handleCopyLink}
                  >
                    {copiedLink ? <Check className="size-4 text-emerald-600" /> : <Link2 className="size-4" />}
                  </Button>

                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-8 gap-1.5 px-2.5 text-xs text-neutral-600 hover:text-neutral-900"
                    title="Mở toàn trang"
                    onClick={handleOpenFullPage}
                  >
                    <Maximize2 className="size-3.5" />
                    <span className="hidden sm:inline">Mở toàn trang</span>
                  </Button>
                </>
              )}

              {task && (
                <>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    disabled={isUpdating}
                    className="size-8 text-neutral-500 hover:bg-amber-50 hover:text-amber-700"
                    title={isArchived ? 'Khôi phục từ lưu trữ' : 'Lưu trữ công việc'}
                    onClick={handleToggleArchive}
                  >
                    {isArchived ? <ArchiveRestore className="size-4" /> : <Archive className="size-4" />}
                  </Button>

                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    disabled={isDeleting}
                    className="size-8 text-neutral-500 hover:bg-rose-50 hover:text-rose-600"
                    title="Xóa công việc"
                    onClick={handleDelete}
                  >
                    <Trash2 className="size-4" />
                  </Button>
                </>
              )}

              <div className="mx-1 h-4 w-px bg-neutral-200" />

              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="size-8 text-neutral-500 hover:text-neutral-900"
                title="Đóng (Esc)"
                onClick={close}
              >
                <X className="size-4" />
              </Button>
            </div>
          </div>

          {/* Scrollable Body */}
          <div className="custom-scrollbar flex-1 overflow-y-auto px-6 py-5">
            {isLoading ? (
              <div className="flex h-64 items-center justify-center text-muted-foreground">
                <Loader2 className="size-6 animate-spin" />
              </div>
            ) : isError || !task ? (
              <div className="flex h-64 flex-col items-center justify-center gap-2 text-center text-muted-foreground">
                <p className="text-sm font-medium text-neutral-700">Không thể tải thông tin công việc.</p>
                {fullTaskUrl && (
                  <Button type="button" variant="outline" size="sm" onClick={handleOpenFullPage}>
                    <ExternalLink className="mr-1.5 size-3.5" />
                    Mở trang công việc
                  </Button>
                )}
              </div>
            ) : (
              <div className="space-y-6">
                {/* Inline Editable Title */}
                <div>
                  <input
                    type="text"
                    value={titleValue}
                    onChange={(e) => setTitleValue(e.target.value)}
                    onBlur={handleSaveTitle}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.currentTarget.blur();
                      } else if (e.key === 'Escape') {
                        e.stopPropagation();
                        setTitleValue(task.name);
                        e.currentTarget.blur();
                      }
                    }}
                    placeholder="Tên công việc..."
                    className="w-full rounded-md border border-transparent bg-transparent px-1.5 py-1 text-xl font-bold text-neutral-900 transition hover:border-neutral-200 focus:border-input focus:bg-white focus:outline-none focus:ring-1 focus:ring-ring"
                  />
                </div>

                {/* Inline Properties Table (Plane style) */}
                <div className="rounded-lg border border-neutral-200/80 bg-neutral-50/50 p-3.5">
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    <PropertyRow label="Trạng thái">
                      <TaskStatusPicker taskId={resolvedTaskId} value={task.status} />
                    </PropertyRow>

                    <PropertyRow label="Độ ưu tiên">
                      <TaskPriorityPicker taskId={resolvedTaskId} value={task.priority} />
                    </PropertyRow>

                    <PropertyRow label="Người thực hiện">
                      <TaskAssigneePicker
                        taskId={resolvedTaskId}
                        workspaceId={resolvedWorkspaceId}
                        assignees={task.assignees}
                        assigneeIds={task.assigneeIds}
                      />
                    </PropertyRow>

                    <PropertyRow label="Ngày bắt đầu">
                      <TaskStartDatePicker taskId={resolvedTaskId} value={task.startDate} />
                    </PropertyRow>

                    <PropertyRow label="Hạn chót">
                      <TaskDueDatePicker taskId={resolvedTaskId} value={task.dueDate} />
                    </PropertyRow>

                    <div className="sm:col-span-2">
                      <PropertyRow label="Nhãn">
                        <TaskLabelsPicker taskId={resolvedTaskId} workspaceId={resolvedWorkspaceId} labels={task.labels} />
                      </PropertyRow>
                    </div>
                  </div>
                </div>

                {/* TipTap Description */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-neutral-900">Mô tả</h3>
                    {!isEditingDesc ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="xs"
                        className="h-7 gap-1 px-2 text-xs text-neutral-600"
                        onClick={() => {
                          setDescValue(task.description || '');
                          setIsEditingDesc(true);
                        }}
                      >
                        <Pencil className="size-3" />
                        Chỉnh sửa
                      </Button>
                    ) : null}
                  </div>

                  {isEditingDesc ? (
                    <div className="space-y-2">
                      <RichTextEditor
                        autoFocus
                        value={descValue}
                        onChange={setDescValue}
                        placeholder="Thêm mô tả chi tiết, checklist hoặc liên kết tài liệu..."
                        minHeightClassName="min-h-[160px]"
                        disabled={isUpdating}
                      />
                      <div className="flex items-center justify-end gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={isUpdating}
                          onClick={() => {
                            setDescValue(task.description || '');
                            setIsEditingDesc(false);
                          }}
                        >
                          Hủy
                        </Button>
                        <Button type="button" size="sm" disabled={isUpdating} onClick={handleSaveDesc}>
                          {isUpdating ? 'Đang lưu...' : 'Lưu mô tả'}
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div
                      onClick={(e) => {
                        const target = e.target as HTMLElement;
                        if (target.closest('a') || target.closest('input')) return;
                        setDescValue(task.description || '');
                        setIsEditingDesc(true);
                      }}
                      className="cursor-text rounded-lg border border-transparent bg-neutral-50/70 p-3.5 transition hover:border-neutral-200 hover:bg-neutral-50"
                      title="Nhấn để chỉnh sửa mô tả"
                    >
                      <RichTextViewer
                        content={task.description}
                        emptyFallback={
                          <span className="text-sm italic text-muted-foreground">
                            Chưa có mô tả. Nhấn vào đây để thêm mô tả công việc...
                          </span>
                        }
                      />
                    </div>
                  )}
                </div>

                {/* Attachments */}
                {resolvedWorkspaceId && resolvedTaskId && (
                  <AssetAttachmentSection
                    workspaceId={resolvedWorkspaceId}
                    entityType="TASK"
                    entityId={resolvedTaskId}
                    title="Tài liệu & Tệp đính kèm"
                  />
                )}

                {/* Comments */}
                {resolvedWorkspaceId && resolvedTaskId && <TaskComments taskId={resolvedTaskId} workspaceId={resolvedWorkspaceId} />}
              </div>
            )}
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
};

interface PropertyRowProps {
  label: string;
  children: React.ReactNode;
}

const PropertyRow = ({ label, children }: PropertyRowProps) => (
  <div className="flex min-w-0 items-center gap-2">
    <span className="w-28 shrink-0 text-xs font-medium text-muted-foreground">{label}</span>
    <div className="min-w-0 flex-1">{children}</div>
  </div>
);
