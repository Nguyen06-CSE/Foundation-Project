// src/components/shared/ai/MarkdownText.tsx

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/utils/cn";

interface MarkdownTextProps {
  children: string;
  className?: string;
}

function safeHref(href?: string): string | null {
  if (!href) return null;
  if (/^https?:\/\//.test(href)) return href;
  // Allow same-origin paths, but not protocol-relative URLs such as //evil.com.
  return href.startsWith("/") && !href.startsWith("//") ? href : null;
}

/**
 * Renders extracted sentences that may still carry inline Markdown (code,
 * emphasis, links). Raw HTML is never enabled: react-markdown escapes it.
 */
export function MarkdownText({ children, className }: MarkdownTextProps) {
  return (
    <div
      className={cn(
        "text-sm leading-relaxed text-gray-800",
        "[&_p]:m-0 [&_p+p]:mt-1",
        "[&_ul]:my-1 [&_ul]:list-disc [&_ul]:pl-4 [&_ol]:my-1 [&_ol]:list-decimal [&_ol]:pl-4",
        "[&_code]:rounded [&_code]:bg-gray-100 [&_code]:px-1 [&_code]:py-0.5 [&_code]:text-[0.9em]",
        "[&_a]:font-medium [&_a]:text-primary-600 [&_a]:underline",
        className,
      )}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children: label }) => {
            const safe = safeHref(href);
            return safe ? (
              <a href={safe} target="_blank" rel="noreferrer noopener">
                {label}
              </a>
            ) : (
              <span>{label}</span>
            );
          },
          table: ({ children: rows }) => (
            <div className="my-1 overflow-x-auto">
              <table className="min-w-full text-xs">{rows}</table>
            </div>
          ),
          pre: ({ children: block }) => (
            <pre className="my-1 overflow-x-auto rounded-md bg-gray-900 p-2 text-xs text-gray-100">
              {block}
            </pre>
          ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

export default MarkdownText;
