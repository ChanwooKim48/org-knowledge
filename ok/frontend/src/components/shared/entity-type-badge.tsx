import {
  User,
  FolderKanban,
  Scale,
  Calendar,
  type LucideIcon,
} from "lucide-react";

interface EntityTypeConfig {
  icon: LucideIcon;
  colorClass: string;
  label: string;
}

const ENTITY_TYPE_MAP: Record<string, EntityTypeConfig> = {
  person: { icon: User, colorClass: "bg-blue-100 text-blue-700", label: "Person" },
  project: { icon: FolderKanban, colorClass: "bg-violet-100 text-violet-700", label: "Project" },
  decision: { icon: Scale, colorClass: "bg-amber-100 text-amber-700", label: "Decision" },
  event: { icon: Calendar, colorClass: "bg-green-100 text-green-700", label: "Event" },
};

const DEFAULT_CONFIG: EntityTypeConfig = {
  icon: User,
  colorClass: "bg-gray-100 text-gray-700",
  label: "Entity",
};

export function getEntityTypeConfig(entityType: string): EntityTypeConfig {
  return ENTITY_TYPE_MAP[entityType] || DEFAULT_CONFIG;
}

export function EntityTypeBadge({
  entityType,
  size = 12,
}: {
  entityType: string;
  size?: number;
}) {
  const config = getEntityTypeConfig(entityType);
  const Icon = config.icon;

  return (
    <span
      data-testid="entity-type-badge"
      className={`inline-flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-xs font-medium ${config.colorClass}`}
    >
      <Icon size={size} />
      {config.label}
    </span>
  );
}
