'use client';

import { Node, mergeAttributes } from '@tiptap/core';
import { Highlight } from '@tiptap/extension-highlight';
import { Link } from '@tiptap/extension-link';
import { Placeholder } from '@tiptap/extension-placeholder';
import { TaskItem } from '@tiptap/extension-task-item';
import { TaskList } from '@tiptap/extension-task-list';
import { Underline } from '@tiptap/extension-underline';
import { EditorContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import {
  Bold,
  CheckSquare,
  Code,
  Code2,
  Heading2,
  Heading3,
  Highlighter,
  Italic,
  Link as LinkIcon,
  List,
  ListOrdered,
  Quote,
  Redo,
  Strikethrough,
  Underline as UnderlineIcon,
  Undo,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { useEffect, useMemo } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

export const MentionNode = Node.create({
  name: 'mention',
  group: 'inline',
  inline: true,
  selectable: false,
  atom: true,

  addAttributes() {
    return {
      id: {
        default: null,
        parseHTML: (element) => element.getAttribute('data-id'),
        renderHTML: (attributes) => (attributes.id ? { 'data-id': attributes.id } : {}),
      },
      label: {
        default: null,
        parseHTML: (element) => element.getAttribute('data-label'),
        renderHTML: (attributes) => (attributes.label ? { 'data-label': attributes.label } : {}),
      },
    };
  },

  parseHTML() {
    return [{ tag: 'span[data-type="mention"]' }];
  },

  renderHTML({ node, HTMLAttributes }) {
    return [
      'span',
      mergeAttributes(
        {
          'data-type': 'mention',
          class: 'inline-flex items-center rounded bg-blue-100 px-1.5 py-0.5 text-xs font-semibold text-blue-700 mx-0.5 align-baseline',
        },
        HTMLAttributes,
      ),
      `@${node.attrs.label ?? node.attrs.id ?? ''}`,
    ];
  },

  renderText({ node }) {
    return `@${node.attrs.label ?? node.attrs.id ?? ''}`;
  },
});

const HTML_TAG_REGEX = /<\/?[a-z][\s\S]*>/i;

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

export function normalizeRichTextContent(value?: string | null): string {
  if (!value) return '';
  const trimmed = value.trim();
  if (!trimmed) return '';

  if (HTML_TAG_REGEX.test(trimmed)) {
    return value;
  }

  return value
    .split('\n')
    .map((line) => (line.length > 0 ? `<p>${escapeHtml(line)}</p>` : '<p></p>'))
    .join('');
}

export function isRichTextEmpty(value?: string | null): boolean {
  if (!value) return true;
  const trimmed = value.trim();
  if (!trimmed) return true;
  if (!HTML_TAG_REGEX.test(trimmed)) return false;

  const textOnly = trimmed
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/g, ' ')
    .trim();
  return textOnly.length === 0;
}

export interface RichTextEditorProps {
  value?: string | null;
  onChange?: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  editorClassName?: string;
  minHeightClassName?: string;
  autoFocus?: boolean;
}

export const RichTextEditor = ({
  value,
  onChange,
  placeholder = 'Nhập nội dung...',
  disabled = false,
  className,
  editorClassName,
  minHeightClassName = 'min-h-[160px]',
  autoFocus = false,
}: RichTextEditorProps) => {
  const normalizedInitial = useMemo(() => normalizeRichTextContent(value), []); // eslint-disable-line react-hooks/exhaustive-deps

  const editor = useEditor({
    immediatelyRender: false,
    autofocus: autoFocus ? 'end' : false,
    editable: !disabled,
    extensions: [
      StarterKit.configure({
        link: false,
        underline: false,
      }),
      Underline,
      Highlight.configure({ multicolor: true }),
      Placeholder.configure({ placeholder }),
      TaskList,
      TaskItem.configure({ nested: true }),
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
      if (instance.isEmpty) {
        onChange?.('');
      } else {
        onChange?.(instance.getHTML());
      }
    },
    editorProps: {
      attributes: {
        class: cn(
          'prose prose-sm prose-slate max-w-none focus:outline-none px-3 py-2.5 text-sm leading-relaxed text-neutral-800 tiptap rich-text-compact',
          minHeightClassName,
          editorClassName,
        ),
      },
    },
  });

  useEffect(() => {
    if (!editor) return;
    editor.setEditable(!disabled);
  }, [editor, disabled]);

  useEffect(() => {
    if (!editor) return;
    const incoming = normalizeRichTextContent(value);
    const current = editor.isEmpty ? '' : editor.getHTML();

    if (incoming !== current) {
      editor.commands.setContent(incoming, { emitUpdate: false });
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
    <div
      className={cn(
        'flex flex-col overflow-hidden rounded-md border border-input bg-background shadow-sm transition-colors focus-within:ring-1 focus-within:ring-ring',
        disabled && 'cursor-not-allowed opacity-60',
        className,
      )}
    >
      {/* Compact Toolbar */}
      <div className="flex flex-wrap items-center gap-0.5 border-b border-input bg-neutral-50/80 px-1.5 py-1">
        <ToolbarButton
          title="Hoàn tác (Ctrl+Z)"
          disabled={disabled || !editor?.can().undo()}
          onClick={() => editor?.chain().focus().undo().run()}
        >
          <Undo className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Làm lại (Ctrl+Y)"
          disabled={disabled || !editor?.can().redo()}
          onClick={() => editor?.chain().focus().redo().run()}
        >
          <Redo className="size-3.5" />
        </ToolbarButton>

        <ToolbarDivider />

        <ToolbarButton
          title="Tiêu đề 2"
          active={editor?.isActive('heading', { level: 2 })}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}
        >
          <Heading2 className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Tiêu đề 3"
          active={editor?.isActive('heading', { level: 3 })}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleHeading({ level: 3 }).run()}
        >
          <Heading3 className="size-3.5" />
        </ToolbarButton>

        <ToolbarDivider />

        <ToolbarButton
          title="In đậm (Ctrl+B)"
          active={editor?.isActive('bold')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleBold().run()}
        >
          <Bold className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="In nghiêng (Ctrl+I)"
          active={editor?.isActive('italic')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleItalic().run()}
        >
          <Italic className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Gạch chân (Ctrl+U)"
          active={editor?.isActive('underline')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleUnderline().run()}
        >
          <UnderlineIcon className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Gạch ngang"
          active={editor?.isActive('strike')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleStrike().run()}
        >
          <Strikethrough className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Tô màu nổi bật"
          active={editor?.isActive('highlight')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleHighlight({ color: '#fef08a' }).run()}
        >
          <Highlighter className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Mã nội dòng (Inline Code)"
          active={editor?.isActive('code')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleCode().run()}
        >
          <Code className="size-3.5" />
        </ToolbarButton>

        <ToolbarDivider />

        <ToolbarButton
          title="Danh sách gạch đầu dòng"
          active={editor?.isActive('bulletList')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleBulletList().run()}
        >
          <List className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Danh sách đánh số"
          active={editor?.isActive('orderedList')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleOrderedList().run()}
        >
          <ListOrdered className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Danh sách kiểm tra (Checklist)"
          active={editor?.isActive('taskList')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleTaskList().run()}
        >
          <CheckSquare className="size-3.5" />
        </ToolbarButton>

        <ToolbarDivider />

        <ToolbarButton
          title="Trích dẫn"
          active={editor?.isActive('blockquote')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleBlockquote().run()}
        >
          <Quote className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton
          title="Khối mã (Code Block)"
          active={editor?.isActive('codeBlock')}
          disabled={disabled}
          onClick={() => editor?.chain().focus().toggleCodeBlock().run()}
        >
          <Code2 className="size-3.5" />
        </ToolbarButton>
        <ToolbarButton title="Chèn liên kết URL" active={editor?.isActive('link')} disabled={disabled} onClick={handleSetLink}>
          <LinkIcon className="size-3.5" />
        </ToolbarButton>
      </div>

      {/* Editable Content Area */}
      <div className="flex-1 overflow-y-auto">
        <EditorContent editor={editor} />
      </div>
    </div>
  );
};

interface ToolbarButtonProps {
  title: string;
  active?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}

const ToolbarButton = ({ title, active, disabled, onClick, children }: ToolbarButtonProps) => (
  <Button
    type="button"
    variant="ghost"
    size="sm"
    title={title}
    disabled={disabled}
    onClick={onClick}
    className={cn(
      'h-7 w-7 p-0 text-neutral-600 hover:bg-neutral-200/70 hover:text-neutral-900',
      active && 'bg-white text-blue-600 shadow-2xs ring-1 ring-neutral-200 hover:bg-white hover:text-blue-700',
    )}
  >
    {children}
  </Button>
);

const ToolbarDivider = () => <div className="mx-0.5 h-4 w-px bg-neutral-200" />;

export interface RichTextViewerProps {
  content?: string | null;
  className?: string;
  emptyFallback?: ReactNode;
}

export const RichTextViewer = ({ content, className, emptyFallback = null }: RichTextViewerProps) => {
  const isEmpty = isRichTextEmpty(content);
  const normalized = useMemo(() => normalizeRichTextContent(content), [content]);

  const editor = useEditor({
    immediatelyRender: false,
    editable: false,
    extensions: [
      StarterKit.configure({
        link: false,
        underline: false,
      }),
      Underline,
      Highlight.configure({ multicolor: true }),
      TaskList,
      TaskItem.configure({ nested: true }),
      MentionNode,
      Link.configure({
        openOnClick: true,
        autolink: true,
        HTMLAttributes: {
          target: '_blank',
          rel: 'noopener noreferrer',
          class: 'text-blue-600 underline underline-offset-2 hover:text-blue-700 cursor-pointer',
        },
      }),
    ],
    content: normalized,
    editorProps: {
      attributes: {
        class: 'prose prose-sm prose-slate max-w-none focus:outline-none text-sm leading-relaxed text-neutral-800 tiptap rich-text-compact',
      },
    },
  });

  useEffect(() => {
    if (!editor) return;
    if (editor.getHTML() !== normalized) {
      editor.commands.setContent(normalized, { emitUpdate: false });
    }
  }, [editor, normalized]);

  if (isEmpty) {
    return <>{emptyFallback}</>;
  }

  return (
    <div className={cn('break-words', className)}>
      <EditorContent editor={editor} />
    </div>
  );
};
