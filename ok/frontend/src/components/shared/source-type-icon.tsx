import {
  Calendar,
  MessageSquare,
  FileText,
  FileUp,
  Mail,
  BookOpen,
  type LucideIcon,
} from "lucide-react";

interface SourceTypeConfig {
  icon: LucideIcon;
  colorClass: string;
  label: string;
}

const SOURCE_TYPE_MAP: Record<string, SourceTypeConfig> = {
  meeting: { icon: Calendar, colorClass: "bg-blue-100 text-blue-700", label: "Meeting" },
  slack: { icon: MessageSquare, colorClass: "bg-purple-100 text-purple-700", label: "Slack" },
  google_drive: { icon: FileText, colorClass: "bg-green-100 text-green-700", label: "Document" },
  upload: { icon: FileUp, colorClass: "bg-green-100 text-green-700", label: "Document" },
  email: { icon: Mail, colorClass: "bg-amber-100 text-amber-700", label: "Email" },
  email_google: { icon: Mail, colorClass: "bg-amber-100 text-amber-700", label: "Email" },
  email_microsoft: { icon: Mail, colorClass: "bg-amber-100 text-amber-700", label: "Email" },
  confluence: { icon: BookOpen, colorClass: "bg-blue-100 text-blue-700", label: "Confluence" },
};

const DEFAULT_CONFIG: SourceTypeConfig = {
  icon: FileText,
  colorClass: "bg-gray-100 text-gray-700",
  label: "Source",
};

export function getSourceTypeConfig(sourceType: string): SourceTypeConfig {
  return SOURCE_TYPE_MAP[sourceType] || DEFAULT_CONFIG;
}

export function SourceTypeIcon({
  sourceType,
  size = 14,
}: {
  sourceType: string;
  size?: number;
}) {
  const config = getSourceTypeConfig(sourceType);
  const Icon = config.icon;

  return (
    <span
      data-testid="source-type-icon"
      className={`inline-flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-xs font-medium ${config.colorClass}`}
    >
      <Icon size={size} />
      {config.label}
    </span>
  );
}
