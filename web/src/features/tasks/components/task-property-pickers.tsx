'use client';

import { addDays, format } from 'date-fns';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Calendar as CalendarIcon,
  Check,
  Circle,
  CircleCheck,
  CircleDashed,
  CircleDot,
  CircleDotDashed,
  Copy,
  Minus,
  Search,
  Tag,
  UserPlus,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Calendar } from '@/components/ui/calendar';
import { Input } from '@/components/ui/input';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { useGetMembers } from '@/features/members/api/use-get-members';
import { MemberAvatar } from '@/features/members/components/member-avatar';
import { useUpdateTask } from '@/features/tasks/api/use-update-task';
import { TaskDate } from '@/features/tasks/components/task-date';
import { TaskLabels, getDeterministicLabelColor } from '@/features/tasks/components/task-labels';
import { TaskPriorityBadge } from '@/features/tasks/components/task-priority-badge';
import { type PopulatedTask, TaskPriority, TaskStatus } from '@/features/tasks/types';
import { useGetLabels } from '@/features/workspaces/api/use-get-labels';
import { cn } from '@/lib/utils';

const STATUS_OPTIONS: Array<{
  value: TaskStatus;
  label: string;
  icon: typeof Circle;
  iconClassName: string;
}> = [
  { value: TaskStatus.BACKLOG, label: 'Backlog', icon: CircleDashed, iconClassName: 'text-pink-500' },
  { value: TaskStatus.TODO, label: 'Todo', icon: Circle, iconClassName: 'text-red-500' },
  { value: TaskStatus.IN_PROGRESS, label: 'In Progress', icon: CircleDotDashed, iconClassName: 'text-amber-500' },
  { value: TaskStatus.IN_REVIEW, label: 'In Review', icon: CircleDot, iconClassName: 'text-blue-500' },
  { value: TaskStatus.DONE, label: 'Done', icon: CircleCheck, iconClassName: 'text-emerald-500' },
];

const PRIORITY_OPTIONS: Array<{
  value: TaskPriority;
  label: string;
  icon: typeof Minus;
  iconClassName: string;
}> = [
  { value: TaskPriority.URGENT, label: 'Khẩn cấp', icon: AlertTriangle, iconClassName: 'text-red-500' },
  { value: TaskPriority.HIGH, label: 'Cao', icon: ArrowUp, iconClassName: 'text-orange-500' },
  { value: TaskPriority.MEDIUM, label: 'Trung bình', icon: Minus, iconClassName: 'text-blue-500' },
  { value: TaskPriority.LOW, label: 'Thấp', icon: ArrowDown, iconClassName: 'text-slate-500' },
];

interface TaskStatusPickerProps {
  taskId: string;
  value: TaskStatus;
  disabled?: boolean;
  compact?: boolean;
  className?: string;
}

export const TaskStatusPicker = ({ taskId, value, disabled, compact = false, className }: TaskStatusPickerProps) => {
  const [open, setOpen] = useState(false);
  const { mutate: updateTask } = useUpdateTask();

  const current = STATUS_OPTIONS.find((item) => item.value === value) ?? STATUS_OPTIONS[1];
  const CurrentIcon = current.icon;

  const handleSelect = (status: TaskStatus) => {
    setOpen(false);
    if (status === value) return;
    updateTask({
      param: { taskId },
      json: { status },
      silent: true,
    });
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild disabled={disabled}>
        <button
          type="button"
          title={`Trạng thái: ${current.label}`}
          onClick={(e) => e.stopPropagation()}
          className={cn(
            'inline-flex items-center gap-1.5 rounded-md transition hover:bg-neutral-100 focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50',
            compact ? 'p-1' : 'px-2 py-1 text-xs font-medium',
            className,
          )}
        >
          {compact ? (
            <CurrentIcon className={cn('size-4', current.iconClassName)} />
          ) : (
            <Badge variant={value} className="inline-flex items-center gap-1.5 px-2 py-0.5 text-xs font-medium">
              <CurrentIcon className="size-3" />
              <span>{current.label}</span>
            </Badge>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-48 p-1" onClick={(e) => e.stopPropagation()}>
        <div className="px-2 py-1 text-[11px] font-semibold uppercase text-muted-foreground">Trạng thái</div>
        {STATUS_OPTIONS.map((option) => {
          const Icon = option.icon;
          const isSelected = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              onClick={() => handleSelect(option.value)}
              className={cn(
                'flex w-full cursor-pointer items-center justify-between rounded-md px-2 py-1.5 text-xs transition hover:bg-neutral-100',
                isSelected && 'bg-neutral-100/80 font-semibold text-neutral-900',
              )}
            >
              <span className="flex items-center gap-2">
                <Icon className={cn('size-3.5', option.iconClassName)} />
                <span>{option.label}</span>
              </span>
              {isSelected && <Check className="size-3.5 text-primary" />}
            </button>
          );
        })}
      </PopoverContent>
    </Popover>
  );
};

interface TaskPriorityPickerProps {
  taskId: string;
  value?: TaskPriority;
  disabled?: boolean;
  compact?: boolean;
  className?: string;
}

export const TaskPriorityPicker = ({
  taskId,
  value = TaskPriority.MEDIUM,
  disabled,
  compact = false,
  className,
}: TaskPriorityPickerProps) => {
  const [open, setOpen] = useState(false);
  const { mutate: updateTask } = useUpdateTask();

  const handleSelect = (priority: TaskPriority) => {
    setOpen(false);
    if (priority === value) return;
    updateTask({
      param: { taskId },
      json: { priority },
      silent: true,
    });
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild disabled={disabled}>
        <button
          type="button"
          title="Đổi độ ưu tiên"
          onClick={(e) => e.stopPropagation()}
          className={cn(
            'inline-flex items-center rounded-md transition hover:bg-neutral-100 focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50',
            compact ? 'p-0.5' : 'px-1 py-0.5',
            className,
          )}
        >
          <TaskPriorityBadge priority={value} className={compact ? 'px-1.5 py-0.5 text-[10px]' : undefined} />
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-44 p-1" onClick={(e) => e.stopPropagation()}>
        <div className="px-2 py-1 text-[11px] font-semibold uppercase text-muted-foreground">Độ ưu tiên</div>
        {PRIORITY_OPTIONS.map((option) => {
          const Icon = option.icon;
          const isSelected = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              onClick={() => handleSelect(option.value)}
              className={cn(
                'flex w-full cursor-pointer items-center justify-between rounded-md px-2 py-1.5 text-xs transition hover:bg-neutral-100',
                isSelected && 'bg-neutral-100/80 font-semibold text-neutral-900',
              )}
            >
              <span className="flex items-center gap-2">
                <Icon className={cn('size-3.5', option.iconClassName)} />
                <span>{option.label}</span>
              </span>
              {isSelected && <Check className="size-3.5 text-primary" />}
            </button>
          );
        })}
      </PopoverContent>
    </Popover>
  );
};

interface TaskAssigneePickerProps {
  taskId: string;
  workspaceId: string;
  assignees?: PopulatedTask['assignees'];
  assigneeIds?: string[];
  disabled?: boolean;
  compact?: boolean;
  className?: string;
}

export const TaskAssigneePicker = ({
  taskId,
  workspaceId,
  assignees = [],
  assigneeIds,
  disabled,
  compact = false,
  className,
}: TaskAssigneePickerProps) => {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const { data: membersData } = useGetMembers({ workspaceId });
  const { mutate: updateTask } = useUpdateTask();

  const members = useMemo(() => membersData?.documents ?? [], [membersData?.documents]);

  const selectedIds = useMemo(() => {
    if (assigneeIds && assigneeIds.length > 0) return assigneeIds;
    return assignees.map((a) => a.id);
  }, [assigneeIds, assignees]);

  const filteredMembers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return members;
    return members.filter((m) => m.name.toLowerCase().includes(q) || m.email.toLowerCase().includes(q));
  }, [members, search]);

  const handleToggle = (memberId: string) => {
    const exists = selectedIds.includes(memberId);
    const nextIds = exists ? selectedIds.filter((id) => id !== memberId) : [...selectedIds, memberId];

    const optimisticAssignees: PopulatedTask['assignees'] = nextIds
      .map((id) => members.find((m) => (m.$id || m.id) === id) ?? assignees.find((a) => (a.$id || a.id) === id))
      .filter((item): item is NonNullable<typeof item> => Boolean(item));

    updateTask({
      param: { taskId },
      json: { assigneeIds: nextIds },
      silent: true,
      optimisticAssignees,
    });
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild disabled={disabled}>
        <button
          type="button"
          title={assignees.length > 0 ? assignees.map((m) => m.name).join(', ') : 'Giao người thực hiện'}
          onClick={(e) => e.stopPropagation()}
          className={cn(
            'inline-flex max-w-full items-center gap-2 rounded-md text-left text-xs transition hover:bg-neutral-100 focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50',
            compact ? 'p-0.5' : 'min-h-[28px] px-2 py-1',
            className,
          )}
        >
          {assignees.length > 0 ? (
            <div className="flex min-w-0 items-center gap-2">
              <div className="flex shrink-0 items-center -space-x-1.5">
                {assignees.slice(0, 3).map((m) => (
                  <MemberAvatar
                    key={m.id}
                    name={m.name}
                    image={m.avatar_url || (m as { avatarUrl?: string }).avatarUrl}
                    className={cn('border border-white shadow-2xs', compact ? 'size-6' : 'size-5')}
                    fallbackClassName="text-[9px] font-semibold"
                  />
                ))}
                {assignees.length > 3 && (
                  <div
                    className={cn(
                      'flex items-center justify-center rounded-full border border-white bg-neutral-200 text-[9px] font-semibold text-neutral-700',
                      compact ? 'size-6' : 'size-5',
                    )}
                  >
                    +{assignees.length - 3}
                  </div>
                )}
              </div>
              {!compact && <span className="truncate font-medium text-neutral-800">{assignees.map((m) => m.name).join(', ')}</span>}
            </div>
          ) : compact ? (
            <div className="flex size-6 items-center justify-center rounded-full border border-dashed border-neutral-300 bg-neutral-50 text-neutral-400 transition hover:border-neutral-400 hover:text-neutral-600">
              <UserPlus className="size-3" />
            </div>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-muted-foreground">
              <UserPlus className="size-3.5" />
              <span>Chưa giao</span>
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-64 p-2" onClick={(e) => e.stopPropagation()}>
        <div className="relative mb-2">
          <Search className="pointer-events-none absolute left-2 top-2 size-3.5 text-muted-foreground" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Tìm thành viên..." className="h-7 pl-7 text-xs" />
        </div>

        <div className="max-h-56 space-y-0.5 overflow-y-auto">
          {filteredMembers.length === 0 ? (
            <p className="py-4 text-center text-xs text-muted-foreground">Không tìm thấy thành viên.</p>
          ) : (
            filteredMembers.map((member) => {
              const memberId = member.$id || member.id;
              const isSelected = selectedIds.includes(memberId);
              return (
                <button
                  key={memberId}
                  type="button"
                  onClick={() => handleToggle(memberId)}
                  className={cn(
                    'flex w-full cursor-pointer items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left text-xs transition hover:bg-neutral-100',
                    isSelected && 'bg-blue-50/70 font-medium text-blue-900',
                  )}
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <MemberAvatar
                      name={member.name}
                      image={member.avatar_url || member.avatarUrl}
                      className="size-5 shrink-0"
                      fallbackClassName="text-[10px]"
                    />
                    <div className="flex min-w-0 flex-col">
                      <span className="truncate">{member.name}</span>
                      <span className="truncate text-[10px] text-muted-foreground">{member.email}</span>
                    </div>
                  </div>
                  {isSelected && <Check className="size-3.5 shrink-0 text-blue-600" />}
                </button>
              );
            })
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
};

interface TaskDueDatePickerProps {
  taskId: string;
  value?: string | null;
  disabled?: boolean;
  compact?: boolean;
  className?: string;
}

export const TaskDueDatePicker = ({ taskId, value, disabled, compact = false, className }: TaskDueDatePickerProps) => {
  const [open, setOpen] = useState(false);
  const { mutate: updateTask } = useUpdateTask();

  const parsedDate = useMemo(() => {
    if (!value) return undefined;
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? undefined : d;
  }, [value]);

  const [time, setTime] = useState(() => (parsedDate ? format(parsedDate, 'HH:mm') : '17:00'));

  useEffect(() => {
    if (parsedDate) {
      setTime(format(parsedDate, 'HH:mm'));
    }
  }, [parsedDate]);

  const commitDate = (date: Date | null) => {
    updateTask({
      param: { taskId },
      json: { dueDate: date },
      silent: true,
    });
  };

  const handleSelectDay = (day: Date | undefined) => {
    if (!day) return;
    const [hours, minutes] = time.split(':').map(Number);
    const next = new Date(day);
    next.setHours(hours || 0, minutes || 0, 0, 0);
    commitDate(next);
  };

  const handleTimeChange = (nextTime: string) => {
    setTime(nextTime);
    if (!parsedDate) return;
    const [hours, minutes] = nextTime.split(':').map(Number);
    const next = new Date(parsedDate);
    next.setHours(hours || 0, minutes || 0, 0, 0);
    commitDate(next);
  };

  const handlePreset = (daysFromNow: number) => {
    const [hours, minutes] = time.split(':').map(Number);
    const next = addDays(new Date(), daysFromNow);
    next.setHours(hours || 17, minutes || 0, 0, 0);
    commitDate(next);
    setOpen(false);
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild disabled={disabled}>
        <button
          type="button"
          title={parsedDate ? 'Đổi hạn chót' : 'Đặt hạn chót'}
          onClick={(e) => e.stopPropagation()}
          className={cn(
            'inline-flex items-center gap-1 rounded-md text-xs transition hover:bg-neutral-100 focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50',
            compact ? 'px-1.5 py-0.5 text-[11px]' : 'min-h-[28px] gap-1.5 px-2 py-1',
            className,
          )}
        >
          <CalendarIcon className={cn('shrink-0 text-muted-foreground', compact ? 'size-3' : 'size-3.5')} />
          {parsedDate ? (
            <TaskDate value={value || ''} className={cn('font-medium', compact ? 'text-[11px]' : 'text-xs')} />
          ) : compact ? (
            <span className="text-[11px] text-neutral-400">Hạn</span>
          ) : (
            <span className="text-muted-foreground">Chọn hạn chót</span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-auto p-0" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-1 border-b p-2">
          <Button type="button" variant="ghost" size="xs" className="h-6 text-[11px]" onClick={() => handlePreset(0)}>
            Hôm nay
          </Button>
          <Button type="button" variant="ghost" size="xs" className="h-6 text-[11px]" onClick={() => handlePreset(1)}>
            Ngày mai
          </Button>
          <Button type="button" variant="ghost" size="xs" className="h-6 text-[11px]" onClick={() => handlePreset(7)}>
            +7 ngày
          </Button>
        </div>

        <Calendar mode="single" selected={parsedDate} onSelect={handleSelectDay} initialFocus />

        <div className="flex items-center justify-between gap-2 border-t px-3 py-2">
          <span className="text-xs font-medium text-muted-foreground">Giờ</span>
          <Input type="time" value={time} onChange={(e) => handleTimeChange(e.target.value)} className="h-7 w-auto text-xs" />
        </div>

        {parsedDate && (
          <div className="border-t p-1.5">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 w-full text-xs text-rose-600 hover:bg-rose-50 hover:text-rose-700"
              onClick={() => {
                commitDate(null);
                setOpen(false);
              }}
            >
              <X className="mr-1 size-3.5" />
              Xóa hạn chót
            </Button>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
};

interface TaskStartDatePickerProps {
  taskId: string;
  value?: string | null;
  disabled?: boolean;
  compact?: boolean;
  className?: string;
}

export const TaskStartDatePicker = ({ taskId, value, disabled, compact = false, className }: TaskStartDatePickerProps) => {
  const [open, setOpen] = useState(false);
  const { mutate: updateTask } = useUpdateTask();

  const parsedDate = useMemo(() => {
    if (!value) return undefined;
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? undefined : d;
  }, [value]);

  const commitDate = (date: Date | null) => {
    updateTask({
      param: { taskId },
      json: { startDate: date },
      silent: true,
    });
  };

  const handleSelectDay = (day: Date | undefined) => {
    if (!day) return;
    const next = new Date(day);
    next.setHours(9, 0, 0, 0);
    commitDate(next);
    setOpen(false);
  };

  const handlePreset = (daysFromNow: number) => {
    const next = addDays(new Date(), daysFromNow);
    next.setHours(9, 0, 0, 0);
    commitDate(next);
    setOpen(false);
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild disabled={disabled}>
        <button
          type="button"
          title={parsedDate ? 'Đổi ngày bắt đầu' : 'Đặt ngày bắt đầu'}
          onClick={(e) => e.stopPropagation()}
          className={cn(
            'inline-flex items-center gap-1 rounded-md text-xs transition hover:bg-neutral-100 focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50',
            compact ? 'px-1.5 py-0.5 text-[11px]' : 'min-h-[28px] gap-1.5 px-2 py-1',
            className,
          )}
        >
          <CalendarIcon className={cn('shrink-0 text-muted-foreground', compact ? 'size-3' : 'size-3.5')} />
          {parsedDate ? (
            <span className={cn('font-medium text-neutral-700', compact ? 'text-[11px]' : 'text-xs')}>
              {format(parsedDate, 'dd/MM/yyyy')}
            </span>
          ) : compact ? (
            <span className="text-[11px] text-neutral-400">Bắt đầu</span>
          ) : (
            <span className="text-muted-foreground">Chọn ngày bắt đầu</span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-auto p-0" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-1 border-b p-2">
          <Button type="button" variant="ghost" size="xs" className="h-6 text-[11px]" onClick={() => handlePreset(0)}>
            Hôm nay
          </Button>
          <Button type="button" variant="ghost" size="xs" className="h-6 text-[11px]" onClick={() => handlePreset(1)}>
            Ngày mai
          </Button>
          <Button type="button" variant="ghost" size="xs" className="h-6 text-[11px]" onClick={() => handlePreset(7)}>
            +7 ngày
          </Button>
        </div>

        <Calendar mode="single" selected={parsedDate} onSelect={handleSelectDay} initialFocus />
      </PopoverContent>
    </Popover>
  );
};

interface TaskKeyBadgeProps {
  identifier?: string | null;
  className?: string;
}

export const TaskKeyBadge = ({ identifier, className }: TaskKeyBadgeProps) => {
  const [copied, setCopied] = useState(false);

  if (!identifier) return null;

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (typeof navigator === 'undefined' || !navigator.clipboard) return;
    navigator.clipboard.writeText(identifier).then(() => {
      setCopied(true);
      toast.success(`Đã sao chép mã ${identifier}`);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <button
      type="button"
      onClick={handleCopy}
      title={`Sao chép mã ${identifier}`}
      className={cn(
        'inline-flex shrink-0 cursor-pointer items-center gap-1 rounded border border-neutral-200/80 bg-neutral-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold tracking-tight text-neutral-600 transition hover:border-neutral-300 hover:bg-neutral-100 hover:text-neutral-900',
        className,
      )}
    >
      <span>{identifier}</span>
      {copied ? <Check className="size-2.5 text-emerald-600" /> : <Copy className="size-2.5 opacity-50" />}
    </button>
  );
};

interface TaskLabelsPickerProps {
  taskId: string;
  workspaceId: string;
  labels?: string[];
  disabled?: boolean;
  className?: string;
}

export const TaskLabelsPicker = ({ taskId, workspaceId, labels = [], disabled, className }: TaskLabelsPickerProps) => {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const { data: workspaceLabels } = useGetLabels({ workspaceId });
  const { mutate: updateTask } = useUpdateTask();

  const labelColorMap = useMemo(() => {
    const map: Record<string, string> = {};
    workspaceLabels?.forEach((l) => {
      map[l.name] = l.color;
    });
    return map;
  }, [workspaceLabels]);

  const filteredLabels = useMemo(() => {
    const list = workspaceLabels ?? [];
    const q = search.trim().toLowerCase();
    if (!q) return list;
    return list.filter((l) => l.name.toLowerCase().includes(q));
  }, [workspaceLabels, search]);

  const handleToggle = (labelName: string) => {
    const exists = labels.includes(labelName);
    const nextLabels = exists ? labels.filter((l) => l !== labelName) : [...labels, labelName];
    updateTask({
      param: { taskId },
      json: { labels: nextLabels },
      silent: true,
    });
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild disabled={disabled}>
        <button
          type="button"
          onClick={(e) => e.stopPropagation()}
          className={cn(
            'inline-flex min-h-[28px] max-w-full flex-wrap items-center gap-1 rounded-md px-2 py-1 text-left text-xs transition hover:bg-neutral-100 focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50',
            className,
          )}
        >
          {labels.length > 0 ? (
            <TaskLabels labels={labels} labelColorMap={labelColorMap} />
          ) : (
            <span className="inline-flex items-center gap-1.5 text-muted-foreground">
              <Tag className="size-3.5" />
              <span>Gắn nhãn</span>
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-60 p-2" onClick={(e) => e.stopPropagation()}>
        <div className="relative mb-2">
          <Search className="pointer-events-none absolute left-2 top-2 size-3.5 text-muted-foreground" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Tìm nhãn..." className="h-7 pl-7 text-xs" />
        </div>

        <div className="max-h-52 space-y-0.5 overflow-y-auto">
          {filteredLabels.length === 0 ? (
            <p className="py-3 text-center text-xs text-muted-foreground">Chưa có nhãn nào. Thêm nhãn tại Cài đặt phòng ban.</p>
          ) : (
            filteredLabels.map((lbl) => {
              const isSelected = labels.includes(lbl.name);
              const color = lbl.color || getDeterministicLabelColor(lbl.name);
              return (
                <button
                  key={lbl.id}
                  type="button"
                  onClick={() => handleToggle(lbl.name)}
                  className={cn(
                    'flex w-full cursor-pointer items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs transition hover:bg-neutral-100',
                    isSelected && 'bg-neutral-100/80 font-medium',
                  )}
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="size-2.5 shrink-0 rounded-full" style={{ backgroundColor: color }} />
                    <span className="truncate">{lbl.name}</span>
                  </span>
                  {isSelected && <Check className="size-3.5 shrink-0 text-primary" />}
                </button>
              );
            })
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
};
