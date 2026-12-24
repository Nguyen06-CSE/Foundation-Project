// frontend/digital-library/src/components/shared/DocumentContextMenu.tsx
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import { 
  Download, 
  Share2, 
  Heart, 
  Edit2, 
  FolderInput, 
  Trash2,
  MoreVertical,
  ExternalLink,
  Upload,
  FileText // Thêm icon cho markdown nếu muốn
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { useAuthStore } from "@/stores/authStore";

export type DocumentAction = 
  | "view" 
  | "download" 
  | "download-markdown" // Thêm action mới
  | "share" 
  | "favorite" 
  | "rename" 
  | "move" 
  | "delete"
  | "contribute"
  | "save-to-personal"
  | string;

export interface DocumentMenuItem {
  action: string;
  icon: React.ReactNode;
  label: string;
  danger?: boolean;
  disabled?: boolean;
  tooltip?: string;
  onClick?: () => void;
}

export interface DocumentContextMenuProps {
  onAction: (action: DocumentAction | string) => void;
  allowedActions?: DocumentAction[];
  extraItems?: DocumentMenuItem[];
  markdownPath?: string | null; // <-- Bổ sung prop này
}

export function DocumentContextMenu({
  onAction,
  allowedActions,
  extraItems = [],
  markdownPath,
}: DocumentContextMenuProps) {
  const { isAuthenticated } = useAuthStore();
  const [isOpen, setIsOpen] = useState(false);
  const [coords, setCoords] = useState<{ top: number; left: number }>({
    top: 0,
    left: 0,
  });

  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const openedByButtonRef = useRef(false);

  const DEFAULT_ITEMS: DocumentMenuItem[] = [
    { action: "view", icon: <ExternalLink className="h-4 w-4" />, label: "Mở trong thẻ mới" },
    { action: "download", icon: <Download className="h-4 w-4" />, label: "Tải xuống bản gốc" },
    // Nếu tài liệu có markdown_path, tự động hiển thị thêm tùy chọn này
    ...(markdownPath 
      ? [{ action: "download-markdown", icon: <FileText className="h-4 w-4 text-primary-600" />, label: "Tải xuống Markdown (.md)" }] 
      : []),
    { action: "share", icon: <Share2 className="h-4 w-4" />, label: "Chia sẻ" },
    { action: "favorite", icon: <Heart className="h-4 w-4" />, label: "Thêm vào Yêu thích" },
    { action: "rename", icon: <Edit2 className="h-4 w-4" />, label: "Đổi tên" },
    { action: "move", icon: <FolderInput className="h-4 w-4" />, label: "Di chuyển" },
    { action: "delete", icon: <Trash2 className="h-4 w-4" />, label: "Xóa", danger: true },
    ...(isAuthenticated
      ? [
          {
            action: "contribute",
            icon: <Upload className="h-4 w-4 text-primary-600" />,
            label: "Đóng góp vào kho học liệu",
          },
        ]
      : []),
  ];

  let displayItems = DEFAULT_ITEMS;
  if (allowedActions) {
    displayItems = displayItems.filter(item => allowedActions.includes(item.action as DocumentAction));
  }
  
  displayItems = [...displayItems, ...extraItems];
  const hasMenuItems = displayItems.length > 0;

  const openAt = useCallback((x: number, y: number) => {
    openedByButtonRef.current = false;
    setCoords({ top: y, left: x });
    setIsOpen(true);
  }, []);

  const handleToggle = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!isOpen && buttonRef.current) {
      const rect = buttonRef.current.getBoundingClientRect();
      openedByButtonRef.current = true;
      setCoords({
        top: rect.bottom + 4,
        left: rect.left,
      });
    }
    setIsOpen((prev) => !prev);
  };

  // Click chuột phải vào card chứa menu (card có data-document-context-target)
  // sẽ mở context menu tại vị trí con trỏ chuột.
  useEffect(() => {
    if (!hasMenuItems) return;
    const target = buttonRef.current?.closest<HTMLElement>(
      "[data-document-context-target]"
    );
    if (!target) return;

    const handleContextMenu = (event: MouseEvent) => {
      event.preventDefault();
      event.stopPropagation();
      openAt(event.clientX, event.clientY);
    };

    target.addEventListener("contextmenu", handleContextMenu);
    return () => target.removeEventListener("contextmenu", handleContextMenu);
  }, [hasMenuItems, openAt]);

  useLayoutEffect(() => {
    if (!isOpen) return;
    const menu = menuRef.current;
    if (!menu) return;

    const menuRect = menu.getBoundingClientRect();
    const padding = 8;
    let left = coords.left;
    let top = coords.top;

    if (openedByButtonRef.current && buttonRef.current) {
      const buttonRect = buttonRef.current.getBoundingClientRect();
      left = buttonRect.right - menuRect.width;
      top = buttonRect.bottom + 4;
    }

    if (left + menuRect.width > window.innerWidth - padding) {
      left = window.innerWidth - menuRect.width - padding;
    }
    if (top + menuRect.height > window.innerHeight - padding) {
      top = window.innerHeight - menuRect.height - padding;
    }

    left = Math.max(padding, left);
    top = Math.max(padding, top);

    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
  }, [isOpen, coords]);

  useEffect(() => {
    if (!isOpen) return;

    const menu = menuRef.current;
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        menuRef.current &&
        !menuRef.current.contains(target) &&
        buttonRef.current &&
        !buttonRef.current.contains(target)
      ) {
        setIsOpen(false);
      }
    };

    const handleScrollOrResize = (event: Event) => {
      if (event.target === menu) return;
      setIsOpen(false);
    };

    document.addEventListener("mousedown", handleClickOutside);
    window.addEventListener("scroll", handleScrollOrResize, true);
    window.addEventListener("resize", handleScrollOrResize);

    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      window.removeEventListener("scroll", handleScrollOrResize, true);
      window.removeEventListener("resize", handleScrollOrResize);
    };
  }, [isOpen]);

  if (!hasMenuItems) return null;

  return (
    <>
      <Button
        ref={buttonRef}
        type="button"
        variant="ghost"
        size="icon"
        onClick={handleToggle}
        className="h-8 w-8 text-gray-400 hover:text-gray-600 rounded-full focus:outline-none"
      >
        <MoreVertical className="h-5 w-5" />
      </Button>

      {isOpen &&
        createPortal(
          <div
            ref={menuRef}
            style={{
              position: "fixed",
              top: `${coords.top}px`,
              left: `${coords.left}px`,
            }}
            className="z-[9999] max-h-[95vh] overflow-auto min-w-[210px] rounded-xl border border-gray-100 bg-white p-1.5 shadow-lg animate-in fade-in zoom-in-95"
            onClick={(e) => e.stopPropagation()}
          >
            {displayItems.map((item, index) => {
              const isDanger = item.danger;
              const isContribute = item.action === "contribute";
              const isMarkdownDownload = item.action === "download-markdown";
              return (
                <div key={item.action}>
                  {((isDanger && index > 0) || (isContribute && index > 0) || (isMarkdownDownload && index > 0)) && (
                    <div className="my-1 h-px bg-gray-100" />
                  )}
                  <button
                    type="button"
                    disabled={item.disabled}
                    title={item.tooltip}
                    onClick={(e) => {
                      if (item.disabled) return;
                      e.stopPropagation();
                      setIsOpen(false);
                      if (item.onClick) {
                        item.onClick();
                      } else {
                        onAction(item.action);
                      }
                    }}
                    className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                      item.disabled
                        ? "text-gray-400 cursor-not-allowed opacity-60 bg-gray-50/50"
                        : isDanger
                        ? "text-red-600 hover:bg-red-50"
                        : isContribute || isMarkdownDownload
                        ? "text-primary-700 hover:bg-primary-50"
                        : "text-gray-700 hover:bg-gray-100"
                    }`}
                  >
                    {item.icon}
                    <span>{item.label}</span>
                  </button>
                </div>
              );
            })}
          </div>,
          document.body
        )}
    </>
  );
}