import type { SearchMatchField } from "@/types/search";
import { SEARCH_MATCH_FIELDS } from "@/utils/searchFields";
import { cn } from "@/utils/cn";

interface SearchFieldFilterProps {
  fields: SearchMatchField[];
  onToggle: (field: SearchMatchField) => void;
}

const FIELD_LABELS: Record<SearchMatchField, string> = {
  title: "Tiêu đề",
  content: "Nội dung",
  semantic: "Theo nghĩa",
};

export function SearchFieldFilter({ fields, onToggle }: SearchFieldFilterProps) {
  return (
    <div
      className="mt-3 flex flex-wrap items-center gap-3"
      role="group"
      aria-label="Trường tìm kiếm"
    >
      <span className="text-xs text-gray-500">Tìm trong:</span>
      {SEARCH_MATCH_FIELDS.map((field) => {
        const checked = fields.length === 1 && fields.includes(field);
        return (
          <button
            key={field}
            type="button"
            aria-pressed={checked}
            onClick={() => onToggle(field)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs transition-colors",
              checked
                ? "border-primary-500 bg-primary-50 text-primary-700"
                : "border-gray-200 bg-white text-gray-600 hover:bg-gray-50",
            )}
          >
            {FIELD_LABELS[field]}
          </button>
        );
      })}
      {fields.length !== 1 && (
        <span className="text-xs text-gray-500">Kết hợp</span>
      )}
    </div>
  );
}

export default SearchFieldFilter;
