import type { LucideIcon } from "lucide-react";
import { Badge } from "./ui/Badge";
import { Card } from "./ui/Card";
import { EmptyState } from "./ui/EmptyState";
import { PageHeading } from "./ui/PageHeading";

interface Props {
  title: string;
  description: string;
  icon: LucideIcon;
  emptyTitle: string;
  emptyDescription: string;
  capabilities: string[];
}

export function FeaturePlaceholder({
  title,
  description,
  icon,
  emptyTitle,
  emptyDescription,
  capabilities,
}: Props) {
  return (
    <>
      <PageHeading
        title={title}
        description={description}
        action={<Badge tone="blue">Planned</Badge>}
      />
      <Card>
        <EmptyState
          icon={icon}
          title={emptyTitle}
          description={emptyDescription}
        />
      </Card>
      <div className="mt-6 grid gap-4 md:grid-cols-3">
        {capabilities.map((capability, index) => (
          <Card key={capability} className="p-6">
            <p className="eyebrow mb-3">0{index + 1} / Coming next</p>
            <h2 className="text-sm font-medium">{capability}</h2>
          </Card>
        ))}
      </div>
    </>
  );
}
