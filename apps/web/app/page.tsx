import { ArrowDownToLine, ArrowUpRight, Bell, ChevronDown, CircleHelp, Clapperboard, Clock3, Command, Film, FolderOpen, Gauge, Layers3, Plus, Search, Settings2, Sparkles, WandSparkles } from "lucide-react";

const navItems = [
  { label: "Overview", icon: Gauge, active: true },
  { label: "Shorts studio", icon: Clapperboard, badge: "NEW" },
  { label: "AI agents", icon: Sparkles },
  { label: "Content calendar", icon: Clock3 },
];

const recentJobs = [
  { title: "The art of starting over", channel: "Maya Rivers · 42 min", count: "6 clips", status: "Ready", color: "#c1a2ff", progress: 100 },
  { title: "Why your habits don't stick", channel: "The Better Everyday · 1h 08m", count: "4 clips", status: "Analyzing", color: "#83d7cb", progress: 67 },
  { title: "A tiny home, a big life", channel: "Field Notes · 28 min", count: "—", status: "Queued", color: "#f4a16c", progress: 8 },
];

function Brand() {
  return <div className="flex items-center gap-2.5"><div className="grid size-8 place-items-center rounded-xl bg-[#d7f36a] text-[#13150c]"><Film size={18} strokeWidth={2.5} /></div><span className="text-[15px] font-semibold tracking-[-0.04em]">clipforge<span className="text-[#d7f36a]">.</span></span></div>;
}

export default function Home() {
  return (
    <main className="min-h-screen bg-[#10110f] text-[#f1f1ed]">
      <aside className="fixed inset-y-0 left-0 hidden w-[248px] flex-col border-r border-white/[0.07] bg-[#121310] px-4 py-6 lg:flex">
        <div className="px-2"><Brand /></div>
        <button className="mt-9 flex items-center justify-center gap-2 rounded-xl bg-[#d7f36a] px-4 py-3 text-sm font-semibold text-[#16180e] transition hover:bg-[#e2fa85]"><Plus size={17} /> Create new clips</button>
        <div className="mt-9 space-y-1">
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[.16em] text-white/35">Workspace</p>
          {navItems.map(({ label, icon: Icon, badge, active }) => <a key={label} href="#" className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] transition ${active ? "bg-white/[0.08] text-white" : "text-white/55 hover:bg-white/[0.05] hover:text-white"}`}><Icon size={17} strokeWidth={1.8} />{label}{badge && <span className="ml-auto rounded bg-[#d7f36a]/15 px-1.5 py-0.5 text-[9px] font-bold tracking-wide text-[#d7f36a]">{badge}</span>}</a>)}
        </div>
        <div className="mt-9 space-y-1">
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[.16em] text-white/35">Manage</p>
          <a href="#" className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] text-white/55 hover:bg-white/[0.05] hover:text-white"><FolderOpen size={17} strokeWidth={1.8} />My library</a>
          <a href="#" className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] text-white/55 hover:bg-white/[0.05] hover:text-white"><Settings2 size={17} strokeWidth={1.8} />Settings</a>
        </div>
        <div className="mt-auto rounded-xl border border-white/[0.08] bg-white/[0.025] p-3.5">
          <div className="flex items-center justify-between text-xs"><span className="text-white/65">Storage used</span><span className="text-white/40">2.4 / 10 GB</span></div>
          <div className="mt-3 h-1 rounded-full bg-white/10"><div className="h-full w-1/4 rounded-full bg-[#d7f36a]" /></div>
          <button className="mt-3 text-[11px] text-[#d7f36a] hover:text-white">Manage storage <ArrowUpRight className="ml-1 inline" size={12} /></button>
        </div>
        <button className="mt-4 flex items-center gap-3 rounded-xl p-2 text-left hover:bg-white/[0.05]"><div className="grid size-8 place-items-center rounded-full bg-[#7168a9] text-xs font-semibold">MR</div><div className="min-w-0 flex-1"><p className="truncate text-xs font-medium">Maya Rivers</p><p className="mt-0.5 text-[10px] text-white/40">Creator plan</p></div><ChevronDown size={14} className="text-white/35" /></button>
      </aside>

      <section className="min-h-screen lg:pl-[248px]">
        <header className="sticky top-0 z-10 flex h-[68px] items-center justify-between border-b border-white/[0.07] bg-[#10110f]/90 px-5 backdrop-blur-xl md:px-9">
          <div className="flex items-center gap-3 lg:hidden"><Brand /></div>
          <div className="hidden items-center gap-2 text-[12px] text-white/35 lg:flex"><span>Workspace</span><span>/</span><span className="text-white/75">Overview</span></div>
          <div className="flex items-center gap-2.5"><button aria-label="Search" className="grid size-9 place-items-center rounded-lg text-white/45 hover:bg-white/[0.06] hover:text-white"><Search size={17} /></button><button aria-label="Notifications" className="relative grid size-9 place-items-center rounded-lg text-white/45 hover:bg-white/[0.06] hover:text-white"><Bell size={17} /><span className="absolute right-[8px] top-[7px] size-1.5 rounded-full bg-[#d7f36a]" /></button><button className="ml-1 hidden items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-[11px] text-white/55 sm:flex"><Command size={13} />⌘ K</button><div className="ml-1 grid size-8 place-items-center rounded-full bg-[#7168a9] text-[10px] font-semibold lg:hidden">MR</div></div>
        </header>

        <div className="mx-auto max-w-[1280px] px-5 py-9 md:px-9 md:py-11">
          <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end"><div><p className="text-xs text-white/45">Tuesday, December 10</p><h1 className="mt-2 text-[30px] font-medium tracking-[-0.045em] md:text-[36px]">Good morning, Maya <span className="text-[#d7f36a]">✳</span></h1><p className="mt-2 text-[13px] text-white/45">A little momentum goes a long way. Here's your studio today.</p></div><button className="flex w-fit items-center gap-2 rounded-lg border border-white/10 px-3.5 py-2.5 text-xs text-white/65 transition hover:border-white/20 hover:bg-white/[0.04]"><CircleHelp size={15} />Take a tour</button></div>

          <div className="mt-8 grid gap-4 xl:grid-cols-[1.45fr_0.85fr]">
            <div className="relative min-h-[270px] overflow-hidden rounded-2xl border border-[#d7f36a]/15 bg-[radial-gradient(ellipse_at_78%_45%,rgba(215,243,106,.12),transparent_40%),linear-gradient(125deg,#1c2016,#191a17_58%,#181b16)] p-6 md:p-8">
              <div className="absolute -right-14 -top-20 size-72 rounded-full border border-[#d7f36a]/10" /><div className="absolute -right-2 -top-8 size-48 rounded-full border border-[#d7f36a]/10" />
              <div className="relative max-w-[480px]"><span className="inline-flex items-center gap-1.5 rounded-full border border-[#d7f36a]/20 bg-[#d7f36a]/[0.08] px-2.5 py-1 text-[10px] font-medium text-[#d7f36a]"><WandSparkles size={12} />YOUR CREATIVE STUDIO</span><h2 className="mt-5 text-[25px] font-medium leading-[1.2] tracking-[-0.04em] md:text-[30px]">One great video.<br />A week of <span className="text-[#d7f36a]">possibilities.</span></h2><p className="mt-3 max-w-[350px] text-[12px] leading-5 text-white/50">Find the moments people will remember. Your next set of shorts starts with a link.</p>
                <div className="mt-6 flex max-w-[520px] flex-col gap-2 rounded-xl border border-white/10 bg-[#0f100e]/55 p-1.5 backdrop-blur sm:flex-row"><div className="flex min-w-0 flex-1 items-center gap-2 px-2.5"><div className="grid size-7 shrink-0 place-items-center rounded-md bg-white/[0.07]"><ArrowDownToLine className="rotate-45 text-white/50" size={14} /></div><span className="truncate text-[11px] text-white/35">Paste a YouTube video link...</span></div><button className="flex shrink-0 items-center justify-center gap-2 rounded-lg bg-[#d7f36a] px-4 py-2.5 text-[11px] font-semibold text-[#16180e] transition hover:bg-[#e2fa85]">Find my clips <ArrowUpRight size={14} /></button></div>
                <p className="mt-3 text-[10px] text-white/30">You’ll review every moment before anything is rendered.</p>
              </div>
            </div>
            <div className="flex flex-col justify-between rounded-2xl border border-white/[0.07] bg-[#171815] p-6"><div><div className="flex items-center justify-between"><span className="text-[11px] font-medium text-white/50">YOUR WEEK AT A GLANCE</span><span className="rounded-md bg-white/[0.05] px-2 py-1 text-[10px] text-white/40">Dec 9 – 15</span></div><div className="mt-7 grid grid-cols-3 gap-3"><div><p className="text-[25px] font-medium tracking-[-.05em]">12</p><p className="mt-1 text-[10px] text-white/40">clips ready</p></div><div><p className="text-[25px] font-medium tracking-[-.05em]">4<span className="text-[#d7f36a]">h</span></p><p className="mt-1 text-[10px] text-white/40">saved this week</p></div><div><p className="text-[25px] font-medium tracking-[-.05em]">3<span className="text-[#d7f36a]">/5</span></p><p className="mt-1 text-[10px] text-white/40">days on track</p></div></div></div><div className="mt-8 flex h-12 items-end gap-2">{[34, 52, 42, 73, 48, 95, 63, 56, 82, 40, 65, 100, 57, 70, 45, 86, 55, 75, 42, 61, 90, 50, 69, 35, 73, 53, 87, 60].map((height, index) => <div key={index} className={`flex-1 rounded-t-[2px] ${index === 11 ? "bg-[#d7f36a]" : "bg-white/[0.12]"}`} style={{ height: `${height}%` }} />)}</div><div className="mt-2 flex justify-between text-[9px] text-white/30"><span>MON</span><span>TODAY</span><span>SUN</span></div></div>
          </div>

          <div className="mt-11 flex items-center justify-between"><div><h2 className="text-[17px] font-medium tracking-[-.03em]">Recent projects</h2><p className="mt-1 text-[11px] text-white/40">Pick up where you left off.</p></div><button className="text-[11px] text-white/50 transition hover:text-[#d7f36a]">View all <ArrowUpRight className="ml-1 inline" size={13} /></button></div>
          <div className="mt-4 overflow-hidden rounded-xl border border-white/[0.07] bg-[#151613]">
            <div className="hidden grid-cols-[minmax(220px,1.8fr)_1fr_.8fr_1fr] gap-4 border-b border-white/[0.06] px-5 py-3 text-[9px] font-medium uppercase tracking-[.13em] text-white/35 md:grid"><span>Project</span><span>Created</span><span>Clips</span><span>Status</span></div>
            {recentJobs.map((job, index) => <div key={job.title} className={`grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4 px-4 py-4 md:grid-cols-[minmax(220px,1.8fr)_1fr_.8fr_1fr] md:px-5 ${index !== recentJobs.length - 1 ? "border-b border-white/[0.055]" : ""}`}><div className="flex min-w-0 items-center gap-3"><div className="relative grid size-[42px] shrink-0 place-items-center overflow-hidden rounded-lg" style={{ background: `${job.color}20` }}><Layers3 size={17} style={{ color: job.color }} /><span className="absolute inset-x-0 bottom-0 h-[2px] bg-white/10"><span className="block h-full" style={{ width: `${job.progress}%`, background: job.color }} /></span></div><div className="min-w-0"><p className="truncate text-[12px] font-medium text-white/85">{job.title}</p><p className="mt-1 truncate text-[10px] text-white/40 md:hidden">{job.channel}</p><p className="mt-1 hidden truncate text-[10px] text-white/40 md:block">{job.channel}</p></div></div><span className="hidden text-[11px] text-white/50 md:block">Today</span><span className="hidden text-[11px] text-white/50 md:block">{job.count}</span><div className="flex items-center justify-end gap-2"><span className={`size-1.5 rounded-full ${job.status === "Ready" ? "bg-[#d7f36a]" : job.status === "Analyzing" ? "bg-[#82c9e4]" : "bg-white/30"}`} /><span className="text-[10px] text-white/60">{job.status}</span><button aria-label={`Open ${job.title}`} className="ml-1 rounded p-1 text-white/30 hover:text-white"><ArrowUpRight size={14} /></button></div></div>)}
          </div>

          <div className="mt-11 mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><div className="flex items-center gap-2"><h2 className="text-[17px] font-medium tracking-[-.03em]">Your creative team</h2><span className="rounded-full border border-[#d7f36a]/20 px-2 py-0.5 text-[9px] text-[#d7f36a]">AI AGENTS</span></div><p className="mt-1 text-[11px] text-white/40">A little help with the bigger picture.</p></div><button className="text-[11px] text-white/50 hover:text-[#d7f36a]">Meet all agents <ArrowUpRight className="ml-1 inline" size={13} /></button></div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[{ name: "Channel strategist", desc: "Build your bigger picture", icon: Sparkles, tag: "ROADMAP" }, { name: "Today's planner", desc: "Your next post, figured out", icon: Clock3, tag: "DAILY" }, { name: "Story & script", desc: "Turn an idea into a story", icon: Film, tag: "CREATE" }, { name: "SEO studio", desc: "Find the right words", icon: Search, tag: "OPTIMIZE" }].map(({ name, desc, icon: Icon, tag }) => <button key={name} className="group rounded-xl border border-white/[0.07] bg-[#151613] p-4 text-left transition hover:border-[#d7f36a]/25 hover:bg-[#191b16]"><div className="flex items-start justify-between"><div className="grid size-8 place-items-center rounded-lg bg-white/[0.06] text-[#d7f36a]"><Icon size={16} /></div><span className="text-[9px] tracking-[.12em] text-white/30">{tag}</span></div><p className="mt-4 text-[12px] font-medium text-white/80">{name}</p><div className="mt-1 flex items-center justify-between"><p className="text-[10px] text-white/40">{desc}</p><ArrowUpRight size={13} className="text-white/25 transition group-hover:text-[#d7f36a]" /></div></button>)}</div>

          <footer className="mt-12 flex flex-col gap-2 border-t border-white/[0.06] pt-5 text-[10px] leading-5 text-white/35 sm:flex-row sm:items-center sm:justify-between"><span>ClipForge AI · Your creative work, in good hands.</span><span>Only process videos you own or have permission to use. Follow copyright law and YouTube Terms of Service.</span></footer>
        </div>
      </section>
    </main>
  );
}
