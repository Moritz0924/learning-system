"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type CSSProperties, useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/providers/auth-provider";
import { LanguageToggle } from "@/components/language-toggle";
import { MdAccountCircle, MdExpandLess, MdChevronLeft, MdChevronRight, MdArrowUpward, MdExpandMore, MdPause, MdPlayArrow } from "react-icons/md";
import { useLocale } from "@/components/providers/locale-provider";
import { useLearning } from "@/components/learning-provider";
import { navItems } from "@/lib/learning-data";

export function StudyPulse() {
  const { t } = useLocale();
  const { state, goalBootstrap, tutorRunPhase, status } = useLearning();
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const tasks = state.today_tasks;
  const pending = tasks.filter(task => !["completed", "done"].includes(task.status));
  const stage = state.roadmap?.stages.find(item => item.status === "current");
  const working = ["preparing", "retrieving", "writing", "awaiting_approval"].includes(tutorRunPhase);
  const lines = [
    tasks.length ? t("pulse.done", { done: tasks.length - pending.length, total: tasks.length }) : t("shell.noTasks"),
    pending.length ? t("pulse.remaining", { minutes: pending.reduce((sum, task) => sum + task.estimated_minutes, 0) }) : "",
    stage ? t("pulse.stage", { progress: Math.round(stage.progress * 100) }) : "",
    status !== t("provider.waitingPath") ? status : ""
  ].filter(Boolean);
  const ready = goalBootstrap === "loaded" || goalBootstrap === "no_goal";
  const rotating = ready && !working && lines.length > 1;
  const active = index % lines.length;
  const text = !ready ? t(goalBootstrap === "failed" ? "provider.runFailed" : "common.loading")
    : working ? t(`tutor.phase.${tutorRunPhase}`) : lines[active];

  useEffect(() => {
    if (!rotating || paused || hovered || open) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const timer = window.setInterval(() => {
      if (!document.hidden && !motion.matches) setIndex(value => value + 1);
    }, 5200);
    return () => window.clearInterval(timer);
  }, [rotating, paused, hovered, open]);

  return (
    <div className="study-pulse" onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
      onKeyDown={event => { if (event.key === "Escape" && open) { event.stopPropagation(); setOpen(false); trigger.current?.focus(); } }} data-working={working} onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}>
      <button type="button" ref={trigger} title={text} disabled={!ready} aria-expanded={open} onClick={() => setOpen(value => !value)}>
        <span className="signal" aria-hidden="true"><i /><i /><i /></span>
        <span className="pulse-window"><span key={text}>{text}</span></span>
        {ready && <MdExpandMore aria-hidden="true" />}
      </button>
      {open && ready && <div className="pulse-detail">
        {lines.map((line, i) => (
          <button type="button" key={i} aria-pressed={i === active} onClick={() => {
            setIndex(i);
            setOpen(false);
            trigger.current?.focus();
          }}>{line}</button>
        ))}
      </div>}
      {rotating && <button type="button" className="pulse-pause" title={t(paused ? "pulse.play" : "pulse.pause")} onClick={() => setPaused(value => !value)}>
        {paused ? <MdPlayArrow /> : <MdPause />}
      </button>}
    </div>
  );
}

export function StudyDock() {
  const pathname = usePathname();
  const router = useRouter();
  const { t } = useLocale();
  const dock = useRef<HTMLElement>(null);
  const start = useRef<number | null>(null);
  const dragged = useRef(false);
  const wheelTime = useRef(0);
  const count = navItems.length;
  const selected = navItems.findIndex(item => item.href === pathname);
  const step = useCallback((direction: number) => {
    router.push(navItems[(selected + direction + count) % count].href);
  }, [count, router, selected]);

  useEffect(() => {
    const nav = dock.current;
    if (!nav) return;
    const wheel = (event: WheelEvent) => {
      if (event.ctrlKey) return;
      const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
      if (!delta) return;
      event.preventDefault();
      const now = performance.now();
      if (now - wheelTime.current < 470 || Math.abs(delta) < 2) return;
      wheelTime.current = now;
      step(Math.sign(delta));
    };
    nav.addEventListener("wheel", wheel, { passive: false });
    return () => nav.removeEventListener("wheel", wheel);
  }, [step]);

  useEffect(() => {
    const bar = dock.current?.closest<HTMLElement>(".studio, .configuration");
    if (!bar) return;
    const update = () => {
      const distance = document.documentElement.scrollHeight - innerHeight;
      bar.toggleAttribute("data-scrolled", scrollY > 64);
      bar.style.setProperty("--read", String(distance > 0 ? Math.min(1, scrollY / distance) : 0));
    };
    const observer = new ResizeObserver(update);
    observer.observe(document.body);
    window.addEventListener("scroll", update, { passive: true });
    update();
    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", update);
    };
  }, []);

  return (
    <div className="dock-frame">
      <AccountMenu />
      <div className="dock-controls">
        <button className="dock-step" type="button" aria-label={t("pulse.previous")} title={t("pulse.previous")} onClick={() => step(-1)}>
          <MdChevronLeft size={22} aria-hidden="true" />
        </button>
        <nav ref={dock} className="study-dock" aria-label={t("pulse.navigation")}
          onKeyDown={event => {
            if (!["ArrowRight", "ArrowLeft"].includes(event.key)) return;
            event.preventDefault();
            const direction = event.key === "ArrowRight" ? 1 : -1;
            dock.current?.querySelectorAll("a")[(selected + direction + count) % count]?.focus({preventScroll: true});
            step(direction);
          }}
          onPointerDown={event => {
            start.current = event.clientX;
            dragged.current = false;
          }}
          onPointerMove={event => {
            if (start.current === null) return;
            const dx = event.clientX - start.current;
            if (Math.abs(dx) > 7) {
              dragged.current = true;
              event.currentTarget.setPointerCapture(event.pointerId);
              event.currentTarget.style.setProperty("--drag", Math.max(-90, Math.min(90, dx)) + "px");
            }
          }}
          onPointerCancel={event => {
            start.current = null;
            event.currentTarget.style.removeProperty("--drag");
          }}
          onPointerUp={event => {
            if (start.current !== null) {
              const dx = event.clientX - start.current;
              if (Math.abs(dx) > 30) step(-Math.sign(dx));
            }
            start.current = null;
            event.currentTarget.style.removeProperty("--drag");
          }}
          onClickCapture={event => { if (dragged.current && event.detail) event.preventDefault(); }}
        >
          {navItems.map((item, index) => {
            const half = Math.floor(count / 2);
            const offset = (index - selected + count + half) % count - half;
            return (
              <Link key={item.id} href={item.href} draggable={false} title={t(item.labelKey)}
                aria-current={offset === 0 ? "page" : undefined}
                tabIndex={offset === 0 ? 0 : -1} data-distance={Math.abs(offset)}
                style={{ "--offset": offset } as CSSProperties}>
                <span aria-hidden="true" className="ticks">{Array.from({ length: 9 }, (_, i) => <i key={i} />)}</span>
                <span className="dial-label">{t(item.labelKey)}</span>
              </Link>
            );
          })}
        </nav>
        <button className="dock-step" type="button" aria-label={t("pulse.next")} title={t("pulse.next")} onClick={() => step(1)}>
          <MdChevronRight size={22} aria-hidden="true" />
        </button>
      </div>
      <button className="back-top" type="button" title={t("pulse.top")} onClick={() => window.scrollTo({
        top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"
      })}><MdArrowUpward size={20} /></button>
    </div>
  );
}

function AccountMenu() {
  const { user, logout } = useAuth();
  const { t } = useLocale();
  const [open, setOpen] = useState(false);
  return (
    <div className="account" onKeyDown={event => {
      if (event.key === "Escape" && open) {
        event.stopPropagation();
        setOpen(false);
        event.currentTarget.querySelector("button")?.focus();
      }
    }} onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }}>
      <button className="identity" type="button" title={t("shell.account")} aria-expanded={open}
        onClick={() => setOpen(value => !value)}>
        <MdAccountCircle size={34} />
        <span>{user?.display_name || user?.email || t("shell.account")}</span>
        <MdExpandLess size={20} />
      </button>
      {open && (
        <div className="account-menu">
          <div className="mobile-language"><LanguageToggle /></div>
          <div className="font-semibold text-ink">{user?.display_name}</div>
          <div className="mt-1 text-muted">{user?.email}</div>
          <button data-testid="logout" className="mt-3 rounded-lg border border-line px-3 py-2 text-teal" onClick={() => void logout()} type="button">{t("shell.logOut")}</button>
        </div>
      )}
    </div>
  );
}
