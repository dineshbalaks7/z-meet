import { Compass } from "lucide-react";
import { LinkButton } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";

export function NotFoundPage() {
  return (
    <Card>
      <EmptyState
        icon={Compass}
        title="This page could not be found"
        description="The address may have changed. Your workspace is one click away."
        action={<LinkButton to="/">Back to dashboard</LinkButton>}
      />
    </Card>
  );
}
