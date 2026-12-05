import { useEffect, useMemo, useRef, useState } from "react"
import { makePolicy, type PolicyName } from "../agent/policies.ts"
import { games } from "../games/index.ts"
import type { GameSpec, GameWorld } from "../games/types.ts"
import { FRAME_MS } from "../harness/clock.ts"
import { runMatch, Session, type ClockView } from "../harness/session.ts"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Slider } from "@/components/ui/slider"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PixelCanvas } from "./pixel-canvas.tsx"

const MATCH_FRAMES = 400
const WATCHED_CODES = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Space"]

type Mode = "human" | PolicyName

type Recent = { frame: number; keys: string; decision: boolean; planning: boolean }

type Snap = {
  frame: number
  score: number
  pixels: Uint8ClampedArray
  width: number
  height: number
  view: ClockView | null
  recent: Recent[]
}

function capture(world: GameWorld, view: ClockView | null, recent: Recent[]): Snap {
  const keys = view ? view.reflexKeys.join(" ") || "none" : "keyboard"
  const next = view
    ? [
        ...recent,
        {
          frame: view.frame,
          keys,
          decision: view.decision,
          planning: view.planner === "planning",
        },
      ].slice(-48)
    : recent
  return {
    frame: view?.frame ?? world.score,
    score: world.score,
    pixels: new Uint8ClampedArray(world.pixels),
    width: world.width,
    height: world.height,
    view,
    recent: next,
  }
}

function useStage(game: GameSpec, mode: Mode, delay: number, resetKey: number, listen: boolean) {
  const keys = useRef(new Set<string>())
  const [snap, setSnap] = useState<Snap | null>(null)

  useEffect(() => {
    if (!listen) return
    const held = keys.current
    const down = (event: KeyboardEvent) => {
      if (!WATCHED_CODES.includes(event.code)) return
      event.preventDefault()
      held.add(event.code)
    }
    const up = (event: KeyboardEvent) => {
      held.delete(event.code)
    }
    window.addEventListener("keydown", down)
    window.addEventListener("keyup", up)
    return () => {
      window.removeEventListener("keydown", down)
      window.removeEventListener("keyup", up)
      held.clear()
    }
  }, [listen])

  useEffect(() => {
    const world = game.create()
    const session = mode === "human" ? null : new Session(world, makePolicy(mode), delay)
    let recent: Recent[] = []
    let humanFrame = 0
    let acc = 0
    let last = performance.now()
    let raf = 0
    const step = () => {
      if (session) {
        const view = session.tick()
        const next = capture(world, view, recent)
        recent = next.recent
        setSnap(next)
        return
      }
      world.tick(keys.current)
      recent = [
        ...recent,
        { frame: humanFrame, keys: "human", decision: humanFrame % 4 === 0, planning: false },
      ].slice(-48)
      setSnap({
        frame: humanFrame,
        score: world.score,
        pixels: new Uint8ClampedArray(world.pixels),
        width: world.width,
        height: world.height,
        view: null,
        recent,
      })
      humanFrame += 1
    }
    step()
    const loop = (now: number) => {
      acc += Math.min(200, now - last)
      last = now
      let steps = 0
      while (acc >= FRAME_MS && steps < 4) {
        acc -= FRAME_MS
        steps += 1
        step()
      }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [game, mode, delay, resetKey])

  return snap
}

function ClockReadout({ view }: { view: ClockView | null }) {
  if (!view) {
    return <p className="text-sm text-muted-foreground">Human keys apply on every frame. Agent replies do not.</p>
  }
  const held = view.reflexKeys.length > 0 ? view.reflexKeys.join(" + ") : "none"
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
      <dt className="text-muted-foreground">Game clock</dt>
      <dd>
        frame {view.frame} · {view.elapsedMs} ms
      </dd>
      <dt className="text-muted-foreground">Reflex</dt>
      <dd>{held}</dd>
      <dt className="text-muted-foreground">Planner</dt>
      <dd>{view.planner === "planning" ? "thinking" : "idle"}</dd>
      <dt className="text-muted-foreground">Reply ready</dt>
      <dd>{view.replyReadyFrame ?? "—"}</dd>
      <dt className="text-muted-foreground">Latches at</dt>
      <dd>{view.replyApplyFrame ?? "—"}</dd>
    </dl>
  )
}

function Stage({
  game,
  mode,
  delay,
  resetKey,
  listen,
  scale = 4,
  scoreId,
}: {
  game: GameSpec
  mode: Mode
  delay: number
  resetKey: number
  listen: boolean
  scale?: number
  scoreId?: string
}) {
  const snap = useStage(game, mode, delay, resetKey, listen)
  if (!snap) return null
  return (
    <div className="flex flex-col gap-3">
      <PixelCanvas pixels={snap.pixels} width={snap.width} height={snap.height} scale={scale} label={game.title} />
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary" data-testid={scoreId}>
          Score {snap.score}
        </Badge>
        <Badge variant="outline">{mode}</Badge>
        {mode !== "human" ? <Badge variant="outline">delay {delay}</Badge> : null}
      </div>
      <ClockReadout view={snap.view} />
      <div className="flex gap-0.5" aria-hidden="true">
        {snap.recent.map((item) => (
          <span
            key={item.frame}
            title={`frame ${item.frame}: ${item.keys}`}
            className={item.decision ? "h-3 w-1 bg-amber-300" : "h-3 w-1 bg-muted"}
          />
        ))}
      </div>
    </div>
  )
}

export function Bench() {
  const [gameId, setGameId] = useState(games[0]?.id ?? "kiln-line")
  const [mode, setMode] = useState<Mode>("latch")
  const [delay, setDelay] = useState(8)
  const [resetKey, setResetKey] = useState(0)
  const [tab, setTab] = useState("play")
  const game = games.find((item) => item.id === gameId) ?? games[0]
  const rows = useMemo(
    () =>
      games.map((item) => ({
        game: item,
        latch: runMatch(item.create(), makePolicy("latch"), delay, MATCH_FRAMES),
        snapshot: runMatch(item.create(), makePolicy("snapshot"), delay, MATCH_FRAMES),
      })),
    [delay],
  )

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-6">
      <header className="flex flex-col gap-2">
        <p className="text-xs tracking-[0.18em] text-muted-foreground uppercase">20 fps decision bench</p>
        <h1 className="text-3xl font-semibold tracking-tight">Reflex keeps running while the planner is late</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          A local analog of the public timing rule: the world steps at 20 frames per second, and a reply can change
          keys only at the next decision point, every 4 frames. The reflex sequence keeps playing on the game clock
          while the planner uses its own, slower clock.
        </p>
      </header>

      <div
        data-testid="analog-banner"
        className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm leading-relaxed"
      >
        Unscored timing analog. This page is not a Kaggle submission, not the 32 official games, and not a leaderboard
        score. Official local runs report no score. The scored path is a notebook that writes{" "}
        <span className="font-mono">/kaggle/working/agent.py</span> and runs GGAInferenceServer. This bench does not.
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between text-sm">
          <span>Planner delay</span>
          <span className="font-mono">{delay} frames</span>
        </div>
        <Slider
          min={0}
          max={16}
          step={1}
          value={[delay]}
          onValueChange={(value) => setDelay(value[0] ?? 8)}
          aria-label="Planner delay in frames"
        />
        <p className="text-xs text-muted-foreground">
          Delay 8 is the checked case. Latch plans for the frame when the reply will latch. Snapshot aims at the frame
          it already saw.
        </p>
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="play">Play</TabsTrigger>
          <TabsTrigger value="compare">Compare</TabsTrigger>
          <TabsTrigger value="clocks">Clocks</TabsTrigger>
        </TabsList>

        <TabsContent value="play" className="mt-4">
          <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
            <Card>
              <CardHeader>
                <CardTitle>Original games</CardTitle>
                <CardDescription>Four pixel toys. None of them are the competition games.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                {games.map((item) => (
                  <Button
                    key={item.id}
                    variant={item.id === game.id ? "default" : "outline"}
                    onClick={() => setGameId(item.id)}
                  >
                    {item.title}
                  </Button>
                ))}
                <div className="mt-3 flex flex-col gap-2">
                  {(["human", "latch", "snapshot"] as const).map((item) => (
                    <Button key={item} variant={mode === item ? "secondary" : "ghost"} onClick={() => setMode(item)}>
                      {item}
                    </Button>
                  ))}
                  <Button variant="outline" onClick={() => setResetKey((value) => value + 1)}>
                    Reset
                  </Button>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>{game.title}</CardTitle>
                <CardDescription>{game.brief}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <p className="text-sm text-muted-foreground">{game.controls}</p>
                <Stage
                  game={game}
                  mode={mode}
                  delay={delay}
                  resetKey={resetKey}
                  listen={tab === "play" && mode === "human"}
                  scoreId="live-score"
                />
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="compare" className="mt-4 flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Latch against Snapshot</CardTitle>
              <CardDescription>
                Headless {MATCH_FRAMES}-frame matches at delay {delay}. These numbers are analog scores, not the Kaggle
                leaderboard.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <table className="w-full text-sm" data-testid="compare-table">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 font-medium">Game</th>
                    <th className="py-2 font-medium">Latch</th>
                    <th className="py-2 font-medium">Snapshot</th>
                    <th className="py-2 font-medium">Result</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.game.id} className="border-b border-border/60">
                      <td className="py-2">{row.game.title}</td>
                      <td className="py-2 font-mono" data-testid={`${row.game.id}-latch`}>
                        {row.latch}
                      </td>
                      <td className="py-2 font-mono" data-testid={`${row.game.id}-snapshot`}>
                        {row.snapshot}
                      </td>
                      <td className="py-2">{row.latch > row.snapshot ? "Latch ahead" : "No lead"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Latch live</CardTitle>
                <CardDescription>{game.title}</CardDescription>
              </CardHeader>
              <CardContent>
                <Stage game={game} mode="latch" delay={delay} resetKey={resetKey} listen={false} scale={3} />
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Snapshot live</CardTitle>
                <CardDescription>{game.title}</CardDescription>
              </CardHeader>
              <CardContent>
                <Stage game={game} mode="snapshot" delay={delay} resetKey={resetKey} listen={false} scale={3} />
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="clocks" className="mt-4">
          <div className="grid gap-4 lg:grid-cols-[1fr_280px]">
            <Card>
              <CardHeader>
                <CardTitle>Two clocks</CardTitle>
                <CardDescription>
                  The game and the reflex share the 20 fps clock. The planner’s reply stays queued until the next
                  decision point, so the keys on screen can be the previous sequence while a new plan is already ready.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Stage game={game} mode="latch" delay={delay} resetKey={resetKey} listen={false} />
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>What was left out</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-2 text-sm text-muted-foreground">
                <p>No competition dataset and no official sample games.</p>
                <p>No notebook, no agent.py, and no inference server.</p>
                <p>No cloud model call, and no design aimed at a local 3060.</p>
                <p>The pixel policies run on the CPU inside this page.</p>
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </main>
  )
}
