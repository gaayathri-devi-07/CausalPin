"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  FileJson,
  LoaderCircle,
  Play,
  ShieldCheck,
  Wrench,
} from "lucide-react";

import { api, InvestigationListItem, Scenario, UsageReport } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function DashboardSkeleton() {
  return (
    <div className="grid gap-4 md:grid-cols-4">
      {[0, 1, 2, 3].map((item) => (
        <div key={item} className="h-28 animate-pulse rounded-xl bg-muted" />
      ))}
    </div>
  );
}

export default function Home() {
  const router = useRouter();
  const [usage, setUsage] = useState<UsageReport | null>(null);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [investigations, setInvestigations] = useState<InvestigationListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [running, setRunning] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [alertJson, setAlertJson] = useState(
    '{\n  "service": "payments-api",\n  "metric": "availability",\n  "symptom": "HTTP 500 spike"\n}',
  );
  const [submitError, setSubmitError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [usageResult, scenarioResult, investigationResult] =
          await Promise.all([
            api.usageReport(),
            api.scenarios(),
            api.investigations(),
          ]);
        if (!active) return;
        setUsage(usageResult);
        setScenarios(scenarioResult.items);
        setInvestigations(investigationResult.items);
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof Error
              ? caught.message
              : "Unable to load dashboard",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  async function runScenario(id: string) {
    setRunning(id);
    setError("");
    try {
      const result = await api.runScenario(id);
      router.push(`/investigations/${result.run_id}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Scenario failed");
      setRunning(null);
    }
  }

  async function submitAlert() {
    setSubmitError("");
    let signal: Record<string, unknown>;
    try {
      signal = JSON.parse(alertJson) as Record<string, unknown>;
    } catch {
      setSubmitError("Enter valid JSON.");
      return;
    }
    setRunning("custom");
    try {
      const result = await api.createInvestigation(signal);
      setDialogOpen(false);
      router.push(`/investigations/${result.run_id}`);
    } catch (caught) {
      setSubmitError(
        caught instanceof Error ? caught.message : "Investigation failed",
      );
      setRunning(null);
    }
  }

  return (
    <main className="min-h-screen bg-[#f7f8fa] text-[#111827]">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="flex size-9 items-center justify-center rounded-lg bg-[#173a5e] text-white">
              <Activity className="size-5" />
            </div>
            <div>
              <p className="font-semibold tracking-tight">CausalPin</p>
              <p className="text-xs text-muted-foreground">
                Incident investigation
              </p>
            </div>
          </div>
          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
            <DialogTrigger
              render={<Button><FileJson />Custom Alert</Button>}
            />
            <DialogContent className="sm:max-w-xl">
              <DialogHeader>
                <DialogTitle>Submit custom alert</DialogTitle>
                <DialogDescription>
                  Send an incident signal to the live FastAPI investigation
                  endpoint.
                </DialogDescription>
              </DialogHeader>
              <textarea
                aria-label="Custom alert JSON"
                className="min-h-72 rounded-lg border bg-background p-3 font-mono text-xs outline-none focus:ring-2 focus:ring-ring"
                value={alertJson}
                onChange={(event) => setAlertJson(event.target.value)}
              />
              {submitError && (
                <p className="text-sm text-destructive">{submitError}</p>
              )}
              <DialogFooter>
                <Button
                  onClick={() => void submitAlert()}
                  disabled={running === "custom"}
                >
                  {running === "custom" ? (
                    <LoaderCircle className="animate-spin" />
                  ) : (
                    <Play />
                  )}
                  Run investigation
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-5 py-8 lg:px-8">
        <div className="mb-8">
          <p className="mb-2 text-xs font-medium uppercase tracking-[0.18em] text-[#4f718f]">
            Operations console
          </p>
          <h1 className="text-3xl font-semibold tracking-tight">
            Incident investigation dashboard
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
            Replay deterministic scenarios, submit alerts, and inspect
            evidence-backed causal verdicts.
          </p>
        </div>

        {error && (
          <div className="mb-6 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" />
            <div>
              <p className="font-medium">Unable to complete request</p>
              <p>{error}</p>
            </div>
          </div>
        )}

        {loading ? (
          <DashboardSkeleton />
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  label: "Total runs",
                  value: usage?.total_runs ?? 0,
                  icon: Wrench,
                },
                {
                  label: "LLM models",
                  value: usage?.models_used.length ?? 0,
                  icon: Bot,
                },
                {
                  label: "Tool calls",
                  value: usage?.total_tool_calls ?? 0,
                  icon: Activity,
                },
                {
                  label: "Tokens saved by triage",
                  value: usage?.total_tokens_saved_by_triage ?? 0,
                  icon: ShieldCheck,
                },
              ].map((item) => (
                <Card key={item.label}>
                  <CardHeader>
                    <CardDescription>{item.label}</CardDescription>
                    <CardTitle className="text-3xl">{item.value}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <item.icon className="size-4 text-muted-foreground" />
                  </CardContent>
                </Card>
              ))}
            </section>

            <section className="mt-10">
              <div className="mb-4 flex items-end justify-between">
                <div>
                  <h2 className="text-xl font-semibold">Scenario library</h2>
                  <p className="text-sm text-muted-foreground">
                    Eight deterministic replay scenarios
                  </p>
                </div>
              </div>
              {scenarios.length === 0 ? (
                <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
                  No scenarios available.
                </p>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {scenarios.map((scenario) => (
                    <Card key={scenario.id} className="justify-between">
                      <CardHeader>
                        <div className="flex items-center justify-between">
                          <Badge variant="outline">Scenario {scenario.id}</Badge>
                          {running === scenario.id && (
                            <LoaderCircle className="size-4 animate-spin" />
                          )}
                        </div>
                        <CardTitle className="mt-2">{scenario.title}</CardTitle>
                        <CardDescription>
                          {scenario.failure_classes.join(", ")}
                        </CardDescription>
                      </CardHeader>
                      <CardContent>
                        <Button
                          variant="outline"
                          className="w-full"
                          onClick={() => void runScenario(scenario.id)}
                          disabled={running !== null}
                        >
                          <Play />
                          Run replay
                        </Button>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}
            </section>

            <section className="mt-10">
              <div className="mb-4">
                <h2 className="text-xl font-semibold">Recent investigations</h2>
                <p className="text-sm text-muted-foreground">
                  Latest persisted investigation runs
                </p>
              </div>
              <Card className="p-0">
                {investigations.length === 0 ? (
                  <p className="p-8 text-center text-sm text-muted-foreground">
                    No investigations yet. Run a scenario to begin.
                  </p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Incident</TableHead>
                        <TableHead>Service</TableHead>
                        <TableHead>Verdict</TableHead>
                        <TableHead>Confidence</TableHead>
                        <TableHead>Created</TableHead>
                        <TableHead />
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {investigations.map((item) => (
                        <TableRow key={item.run_id}>
                          <TableCell className="max-w-72 truncate font-medium">
                            {item.title}
                          </TableCell>
                          <TableCell>{item.service}</TableCell>
                          <TableCell>
                            <Badge variant="secondary">{item.status}</Badge>
                          </TableCell>
                          <TableCell>{Math.round(item.confidence * 100)}%</TableCell>
                          <TableCell>{formatDate(item.created_at)}</TableCell>
                          <TableCell>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() =>
                                router.push(`/investigations/${item.run_id}`)
                              }
                            >
                              View <ArrowRight />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </Card>
            </section>
          </>
        )}
      </div>
    </main>
  );
}
