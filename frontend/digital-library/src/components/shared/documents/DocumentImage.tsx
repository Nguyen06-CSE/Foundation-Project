import type { ImgHTMLAttributes } from "react";
import { useDocumentAsset } from "@/hooks/useDocumentAsset";
import { FileText } from "lucide-react";

export function DocumentImage({ src, alt, ...props }: ImgHTMLAttributes<HTMLImageElement>) {
  const image = useDocumentAsset(src);
  if (!image?.url) return <FileText className="h-7 w-7 text-gray-400" aria-hidden />;
  return <img {...props} src={image.url} alt={alt ?? ""} />;
}
