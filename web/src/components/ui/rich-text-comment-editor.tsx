'use client';

import { Highlight } from '@tiptap/extension-highlight';
import { Link } from '@tiptap/extension-link';
import { Placeholder } from '@tiptap/extension-placeholder';
import { TaskItem } from '@tiptap/extension-task-item';
import { TaskList } from '@tiptap/extension-task-list';
import { Underline } from '@tiptap/extension-underline';
import type { Editor } from '@tiptap/react';
import { EditorContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import {
  Bold,
  CheckSquare,
  Code,
  Code2,
  Italic,
  Link as LinkIcon,
  List,
  ListOrdered,
  Strikethrough,
  Underline as UnderlineIcon,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import { MentionNode, normalizeRichTextContent } from '@/components/ui/rich-text-editor';
import { cn } from '@/lib/utils';

export interface CommentMentionOption {
  id: string;
  label: string;
  subtitle?: string;
  avatarUrl?: string | null;
}

interface MentionQueryState {
  active: boolean;
  query: string;
  from: number;
  to: number;
}

export interface RichTextCommentEditorProps {
  value?: string;
  onChange?: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  autoFocus?: boolean;
  className?: string;
  minHeightClassName?: string;
  mentionOptions?: CommentMentionOption[];
  onPasteFiles?: (files: File[]) => void;
  onSubmit?: () => void;
}

const MENTION_REGEX = /@([\p{L}\w]*)$/u;

export const RichTextCommentEditor = ({
  value = '',
  onChange,
  placeholder = 'Viết bình luận...',
  disabled = false,
  autoFocus = false,
  className,
  minHeightClassName = 'min-h-[80px]',
  mentionOptions = [],
  onPasteFiles,
  onSubmit,
}: RichTextCommentEditorProps) => {
  const [mentionState, setMentionState] = useState<MentionQueryState>({
    active: false,
    query: '',
    from: 0,
    to: 0,
  });
  const [mentionIndex, setMentionIndex] = useState(0);

  const filteredMentions = useMemo(() => {
    if (!mentionState.active) return [];
    const q = mentionState.query.trim().toLowerCase();
    if (!q) return mentionOptions;
    return mentionOptions.filter((opt) => opt.label.toLowerCase().includes(q) || (opt.subtitle?.toLowerCase().includes(q) ?? false));
  }, [mentionOptions, mentionState.active, mentionState.query]);

  const mentionStateRef = useRef(mentionState);
  mentionStateRef.current = mentionState;

  const filteredMentionsRef = useRef(filteredMentions);
  filteredMentionsRef.current = filteredMentions;

  const mentionIndexRef = useRef(mentionIndex);
  mentionIndexRef.current = mentionIndex;

  const onPasteFilesRef = useRef(onPasteFiles);
  onPasteFilesRef.current = onPasteFiles;

  const onSubmitRef = useRef(onSubmit);
  onSubmitRef.current = onSubmit;

  const editorRef = useRef<Editor | null>(null);

  const updateMentionQuery = useCallback((instance: Editor) => {
    const { selection } = instance.state;
    if (!selection.empty) {
      setMentionState((prev) => (prev.active ? { active: false, query: '', from: 0, to: 0 } : prev));
      return;
    }

    const { $from } = selection;
    const textBefore = $from.parent.textBetween(0, $from.parentOffset, '\n', '\0');
    const match = textBefore.match(MENTION_REGEX);

    if (match) {
      const matchText = match[0];
      const from = $from.pos - matchText.length;
      const to = $from.pos;
      setMentionState({
        active: true,
        query: match[1] || '',
        from,
        to,
      });
      setMentionIndex(0);
    } else {
      setMentionState((prev) => (prev.active ? { active: false, query: '', from: 0, to: 0 } : prev));
    }
  }, []);

  const insertMention = useCallback((option: CommentMentionOption) => {
    const instance = editorRef.current;
    const state = mentionStateRef.current;
    if (!instance || !state.active) return;

    instance
      .chain()
      .focus()
      .deleteRange({ from: state.from, to: state.to })
      .insertContent([
        {
          type: 'mention',
          attrs: {
            id: option.id,
            label: option.label,
          },
        },
        {
          type: 'text',
          text: ' ',
        },
      ])
      .run();

    setMentionState({ active: false, query: '', from: 0, to: 0 });
  }, []);

  const insertMentionRef = useRef(insertMention);
  insertMentionRef.current = insertMention;

  const normalizedInitial = useMemo(() => normalizeRichTextContent(value), []); // eslint-disable-line react-hooks/exhaustive-deps

  const editor = useEditor({
    immediatelyRender: false,
    autofocus: autoFocus ? 'end' : false,
    editable: !disabled,
    extensions: [
      StarterKit.configure({
        heading: false,
        link: false,
        underline: false,
      }),
      Underline,
      Highlight.configure({ multicolor: true }),
      Placeholder.configure({ placeholder }),
      TaskList,
      TaskItem.configure({ nested: true }),
      MentionNode,
      Link.configure({
        openOnClick: false,
        autolink: true,
        HTMLAttributes: {
          class: 'text-blue-600 underline underline-offset-2 hover:text-blue-700 cursor-pointer',
        },
      }),
    ],
    content: normalizedInitial,
    onUpdate: ({ editor: instance }) => {
      const html = instance.getHTML();
      const isEffectivelyEmpty = instance.isEmpty && !html.includes('data-type="mention"');
      onChange?.(isEffectivelyEmpty ? '' : html);
      updateMentionQuery(instance);
    },
    onSelectionUpdate: ({ editor: instance }) => {
      updateMentionQuery(instance);
    },
    editorProps: {
      attributes: {
        class: cn(
          'prose prose-sm prose-slate max-w-none focus:outline-none px-3 py-2 text-sm leading-relaxed text-neutral-800 tiptap rich-text-compact',
          minHeightClassName,
        ),
      },
      handlePaste: (_view, event) => {
        const clipboardFiles: File[] = [];
        const items = event.clipboardData?.items;

        if (items) {
          for (let i = 0; i < items.length; i++) {
            const item = items[i];
            if (item.kind === 'file') {
              const file = item.getAsFile();
              if (file) clipboardFiles.push(file);
            }
          }
        } else if (event.clipboardData?.files) {
          for (let i = 0; i < event.clipboardData.files.length; i++) {
            clipboardFiles.push(event.clipboardData.files[i]);
          }
        }

        if (clipboardFiles.length > 0 && onPasteFilesRef.current) {
          event.preventDefault();
          onPasteFilesRef.current(clipboardFiles);
          return true;
        }

        return false;
      },
      handleKeyDown: (_view, event) => {
        const currentMention = mentionStateRef.current;
        const options = filteredMentionsRef.current;

        if (currentMention.active && options.length > 0) {
          if (event.key === 'ArrowDown') {
            event.preventDefault();
            setMentionIndex((prev) => (prev + 1) % options.length);
            return true;
          }
          if (event.key === 'ArrowUp') {
            event.preventDefault();
            setMentionIndex((prev) => (prev - 1 + options.length) % options.length);
            return true;
          }
          if (event.key === 'Enter' || event.key === 'Tab') {
            event.preventDefault();
            const chosen = options[mentionIndexRef.current] ?? options[0];
            if (chosen) {
              insertMentionRef.current(chosen);
            }
            return true;
          }
          if (event.key === 'Escape') {
            event.preventDefault();
            setMentionState({ active: false, query: '', from: 0, to: 0 });
            return true;
          }
        }

        if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && onSubmitRef.current) {
          event.preventDefault();
          onSubmitRef.current();
          return true;
        }

        return false;
      },
    },
  });

  editorRef.current = editor;

  useEffect(() => {
    if (!editor) return;
    editor.setEditable(!disabled);
  }, [editor, disabled]);

  useEffect(() => {
    if (!editor) return;
    const incoming = normalizeRichTextContent(value);
    const currentHtml = editor.getHTML();
    const current = editor.isEmpty && !currentHtml.includes('data-type="mention"') ? '' : currentHtml;

    if (incoming !== current) {
      editor.commands.setContent(incoming, { emitUpdate: false });
      if (!incoming) {
        setMentionState({ active: false, query: '', from: 0, to: 0 });
      }
    }
  }, [editor, value]);

  const handleSetLink = () => {
    if (!editor) return;
    const previousUrl = editor.getAttributes('link').href as string | undefined;
    const url = window.prompt('Nhập đường dẫn URL:', previousUrl || 'https://');
    if (url === null) return;
    if (url.trim() === '') {
      editor.chain().focus().extendMarkRange('link').unsetLink().run();
      return;
    }
    editor.chain().focus().extendMarkRange('link').setLink({ href: url.trim() }).run();
  };

  return (
    <div className={cn('relative', className)}>
      {/* Mention Autocomplete Popover */}
      {mentionState.active && filteredMentions.length > 0 && (
        <div className="absolute bottom-full left-0 z-50 mb-1.5 max-h-48 w-64 overflow-y-auto rounded-lg border bg-white p-1 shadow-lg">
          <div className="px-2 py-1 text-[11px] font-semibold uppercase text-muted-foreground">Nhắc tên thành viên</div>
          {filteredMentions.map((opt, idx) => (
            <button
              key={opt.id}
              type="button"
              onMouseDown={(e) => {
                e.preventDefault();
                insertMention(opt);
              }}
              className={cn(
                'flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs transition',
                idx === mentionIndex ? 'bg-neutral-100 font-semibold text-primary' : 'hover:bg-neutral-50',
              )}
            >
              <Avatar className="size-5 shrink-0">
                <AvatarImage src={opt.avatarUrl || undefined} />
                <AvatarFallback className="bg-neutral-200 text-[10px] font-semibold">{opt.label.slice(0, 1).toUpperCase()}</AvatarFallback>
              </Avatar>
              <div className="flex min-w-0 flex-col">
                <span className="truncate">{opt.label}</span>
                {opt.subtitle && <span className="truncate text-[10px] text-muted-foreground">{opt.subtitle}</span>}
              </div>
            </button>
          ))}
        </div>
      )}

      <div
        className={cn(
          'flex flex-col overflow-hidden rounded-md border border-input bg-neutral-50/50 transition-colors focus-within:bg-white focus-within:ring-1 focus-within:ring-ring',
          disabled && 'cursor-not-allowed opacity-60',
        )}
      >
        {/* Slim Comment Formatting Bar */}
        <div className="flex flex-wrap items-center gap-0.5 border-b border-input/70 bg-neutral-50/90 px-1.5 py-1">
          <CommentToolbarButton
            title="In đậm (Ctrl+B)"
            active={editor?.isActive('bold')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleBold().run()}
          >
            <Bold className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton
            title="In nghiêng (Ctrl+I)"
            active={editor?.isActive('italic')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleItalic().run()}
          >
            <Italic className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton
            title="Gạch chân (Ctrl+U)"
            active={editor?.isActive('underline')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleUnderline().run()}
          >
            <UnderlineIcon className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton
            title="Gạch ngang"
            active={editor?.isActive('strike')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleStrike().run()}
          >
            <Strikethrough className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton
            title="Mã nội dòng"
            active={editor?.isActive('code')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleCode().run()}
          >
            <Code className="size-3.5" />
          </CommentToolbarButton>

          <div className="mx-0.5 h-3.5 w-px bg-neutral-200" />

          <CommentToolbarButton
            title="Danh sách gạch đầu dòng"
            active={editor?.isActive('bulletList')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleBulletList().run()}
          >
            <List className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton
            title="Danh sách đánh số"
            active={editor?.isActive('orderedList')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleOrderedList().run()}
          >
            <ListOrdered className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton
            title="Danh sách kiểm tra"
            active={editor?.isActive('taskList')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleTaskList().run()}
          >
            <CheckSquare className="size-3.5" />
          </CommentToolbarButton>

          <div className="mx-0.5 h-3.5 w-px bg-neutral-200" />

          <CommentToolbarButton
            title="Khối mã"
            active={editor?.isActive('codeBlock')}
            disabled={disabled}
            onClick={() => editor?.chain().focus().toggleCodeBlock().run()}
          >
            <Code2 className="size-3.5" />
          </CommentToolbarButton>
          <CommentToolbarButton title="Chèn liên kết" active={editor?.isActive('link')} disabled={disabled} onClick={handleSetLink}>
            <LinkIcon className="size-3.5" />
          </CommentToolbarButton>
        </div>

        <EditorContent editor={editor} />
      </div>
    </div>
  );
};

interface CommentToolbarButtonProps {
  title: string;
  active?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}

const CommentToolbarButton = ({ title, active, disabled, onClick, children }: CommentToolbarButtonProps) => (
  <Button
    type="button"
    variant="ghost"
    size="sm"
    title={title}
    disabled={disabled}
    onClick={onClick}
    className={cn(
      'h-6 w-6 p-0 text-neutral-500 hover:bg-neutral-200/70 hover:text-neutral-900',
      active && 'bg-white text-blue-600 shadow-2xs ring-1 ring-neutral-200 hover:bg-white hover:text-blue-700',
    )}
  >
    {children}
  </Button>
);
