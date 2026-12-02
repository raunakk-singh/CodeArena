import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  motion,
  AnimatePresence,
  MotionConfig,
  useInView,
  useMotionValue,
  useSpring,
  useTransform,
} from 'framer-motion';
import {
  LayoutDashboard,
  Code2,
  Trophy,
  BarChart3,
  History,
  Settings,
  ChevronLeft,
  ChevronRight,
  Search,
  Bell,
  Flame,
  Target,
  TrendingUp,
  Bookmark,
  Play,
  CheckCircle2,
  RotateCcw,
  Loader2,
  Command,
  ArrowUpRight,
  Terminal,
  Calendar,
} from 'lucide-react';
import { getCurrentUser, getProblem, getProblems, getSubmissions } from '../services/auth.js';
import ProblemEditor from '../components/ProblemEditor.jsx';

// ============================================================================
// DESIGN TOKENS & MOTION CONSTANTS
// ============================================================================
const EASE_PREMIUM = [0.22, 1, 0.36, 1]; // Linear / Vercel-inspired smooth cubic-bezier
const EASE_SNAPPY = [0.25, 0.1, 0.25, 1];

// ============================================================================
// NAVIGATION
// ============================================================================
const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'problems', label: 'Problems', icon: Code2, badge: 'New' },
  { id: 'contests', label: 'Contests', icon: Trophy },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'submissions', label: 'Submissions', icon: History },
  { id: 'settings', label: 'Settings', icon: Settings },
];

// REUSABLE PRIMITIVES & MICRO-INTERACTION COMPONENTS
// ============================================================================

/**
 * Smooth Count-Up Number Animation using Framer Motion spring/RAF
 */
function AnimatedCounter({ value, prefix = '', suffix = '', duration = 1.1 }) {
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    let startTimestamp = null;
    let animationFrameId = null;

    const step = (timestamp) => {
      if (!startTimestamp) startTimestamp = timestamp;
      const elapsed = (timestamp - startTimestamp) / 1000;
      const progress = Math.min(elapsed / duration, 1);
      // Cubic ease-out curve for crisp deceleration
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayValue(Math.round(eased * value));

      if (progress < 1) {
        animationFrameId = requestAnimationFrame(step);
      } else {
        setDisplayValue(value);
      }
    };

    animationFrameId = requestAnimationFrame(step);
    return () => {
      if (animationFrameId) cancelAnimationFrame(animationFrameId);
    };
  }, [value, duration]);

  return (
    <span className="tabular-nums tracking-tight">
      {prefix}
      {displayValue.toLocaleString()}
      {suffix}
    </span>
  );
}

/**
 * Tactile Button Wrapper (Requirement G)
 * Hover scale-up, tap scale-down, border/background transitions
 */
function TactileButton({
  children,
  onClick,
  className = '',
  variant = 'secondary',
  loading = false,
  disabled = false,
  title,
  type = 'button',
}) {
  const variants = {
    primary:
      'bg-purple-600 hover:bg-purple-500 text-white border border-purple-400/30 shadow-[0_0_20px_-5px_rgba(168,85,247,0.45)]',
    secondary:
      'bg-zinc-900/90 hover:bg-zinc-800/90 text-zinc-200 border border-zinc-800 hover:border-zinc-700',
    ghost:
      'bg-transparent hover:bg-zinc-800/60 text-zinc-400 hover:text-zinc-100 border border-transparent',
  };

  return (
    <motion.button
      type={type}
      title={title}
      disabled={disabled || loading}
      onClick={onClick}
      whileHover={{ scale: disabled || loading ? 1 : 1.02 }}
      whileTap={{ scale: disabled || loading ? 1 : 0.97 }}
      transition={{ duration: 0.16, ease: EASE_SNAPPY }}
      className={`relative inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-500/60 disabled:opacity-60 disabled:cursor-not-allowed ${variants[variant]} ${className}`}
    >
      {loading && (
        <motion.span
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          className="inline-flex"
        >
          <Loader2 className="w-3.5 h-3.5 animate-spin" />
        </motion.span>
      )}
      {children}
    </motion.button>
  );
}

// ============================================================================
// SKELETON LOADERS (Requirement J)
// ============================================================================
function ShimmerBox({ className = '' }) {
  return (
    <div
      className={`relative overflow-hidden rounded-lg bg-zinc-900/90 border border-zinc-800/60 ${className}`}
    >
      <div className="absolute inset-0 -translate-x-full animate-[shimmer_1.8s_infinite] bg-gradient-to-r from-transparent via-zinc-700/15 to-transparent" />
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.25 }}
      className="space-y-6"
    >
      {/* Welcome Skeleton */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-2.5">
          <ShimmerBox className="h-7 w-64" />
          <ShimmerBox className="h-4 w-96 max-w-full" />
        </div>
        <ShimmerBox className="h-9 w-36" />
      </div>

      {/* Stats Grid Skeleton */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map((i) => (
          <div
            key={i}
            className="p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-4"
          >
            <div className="flex items-center justify-between">
              <ShimmerBox className="h-4 w-28" />
              <ShimmerBox className="h-8 w-8 rounded-lg" />
            </div>
            <ShimmerBox className="h-8 w-24" />
            <div className="space-y-2">
              <ShimmerBox className="h-1.5 w-full rounded-full" />
              <ShimmerBox className="h-3 w-32" />
            </div>
          </div>
        ))}
      </div>

      {/* Heatmap Skeleton */}
      <div className="p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-4">
        <div className="flex items-center justify-between">
          <ShimmerBox className="h-5 w-44" />
          <ShimmerBox className="h-4 w-32" />
        </div>
        <ShimmerBox className="h-28 w-full" />
      </div>

      {/* Charts Grid Skeleton */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-4">
          <ShimmerBox className="h-5 w-36" />
          <ShimmerBox className="h-48 w-full" />
        </div>
        <div className="lg:col-span-4 p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-4">
          <ShimmerBox className="h-5 w-36" />
          <ShimmerBox className="h-48 w-full" />
        </div>
        <div className="lg:col-span-3 p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-4">
          <ShimmerBox className="h-5 w-28" />
          <ShimmerBox className="h-48 w-full" />
        </div>
      </div>

      {/* Bottom Split Skeleton */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7 p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-3">
          <ShimmerBox className="h-5 w-48 mb-2" />
          {[0, 1, 2, 3].map((i) => (
            <ShimmerBox key={i} className="h-14 w-full" />
          ))}
        </div>
        <div className="lg:col-span-5 p-5 rounded-xl bg-zinc-950/80 border border-zinc-800/80 space-y-3">
          <ShimmerBox className="h-5 w-40 mb-2" />
          {[0, 1, 2, 3].map((i) => (
            <ShimmerBox key={i} className="h-14 w-full" />
          ))}
        </div>
      </div>
    </motion.div>
  );
}

// ============================================================================
// COLLAPSIBLE SIDEBAR (Requirement C)
// ============================================================================
function Sidebar({ activeTab, setActiveTab, collapsed, setCollapsed, user }) {
  const [hoveredItem, setHoveredItem] = useState(null);
  const displayName =
    [user?.first_name, user?.second_name].filter(Boolean).join(' ') || 'CodeArena User';
  const initials = displayName
    .split(' ')
    .map((part) => part[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();

  return (
    <motion.aside
      initial={{ x: -24, opacity: 0 }}
      animate={{
        x: 0,
        opacity: 1,
        width: collapsed ? 76 : 248,
      }}
      transition={{
        x: { duration: 0.5, ease: EASE_PREMIUM },
        opacity: { duration: 0.45, ease: EASE_PREMIUM },
        width: { duration: 0.35, ease: EASE_PREMIUM },
      }}
      className="relative z-30 hidden md:flex flex-col h-screen sticky top-0 bg-zinc-950/90 backdrop-blur-xl border-r border-zinc-800/80 select-none shrink-0"
    >
      {/* Brand Header */}
      <div className="h-16 px-4 flex items-center justify-between border-b border-zinc-800/70">
        <div className="flex items-center gap-3 overflow-hidden">
          <motion.div
            whileHover={{ rotate: 6, scale: 1.05 }}
            transition={{ duration: 0.2 }}
            className="w-9 h-9 rounded-xl bg-gradient-to-br from-purple-500 to-violet-700 flex items-center justify-center shrink-0 shadow-[0_0_20px_-3px_rgba(168,85,247,0.55)] border border-purple-300/20"
          >
            <Terminal className="w-4 h-4 text-white" />
          </motion.div>
          <AnimatePresence initial={false}>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -8 }}
                transition={{ duration: 0.2, ease: EASE_PREMIUM }}
                className="flex flex-col whitespace-nowrap"
              >
                <span className="text-sm font-semibold tracking-tight text-zinc-100 flex items-center gap-1.5">
                  CodeArena
                  <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/25">
                    PRO
                  </span>
                </span>
                <span className="text-[11px] text-zinc-500">v2.4 · Competitive</span>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <motion.button
          onClick={() => setCollapsed((prev) => !prev)}
          whileHover={{ scale: 1.08 }}
          whileTap={{ scale: 0.92 }}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="w-7 h-7 rounded-lg bg-zinc-900 border border-zinc-800 hover:border-zinc-700 text-zinc-400 hover:text-zinc-100 flex items-center justify-center transition-colors shrink-0"
        >
          {collapsed ? (
            <ChevronRight className="w-3.5 h-3.5" />
          ) : (
            <ChevronLeft className="w-3.5 h-3.5" />
          )}
        </motion.button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto overflow-x-hidden">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          const isHovered = hoveredItem === item.id;

          return (
            <div
              key={item.id}
              className="relative"
              onMouseEnter={() => setHoveredItem(item.id)}
              onMouseLeave={() => setHoveredItem(null)}
            >
              <button
                onClick={() => setActiveTab(item.id)}
                className={`relative w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors duration-200 group ${
                  isActive
                    ? 'text-white'
                    : 'text-zinc-400 hover:text-zinc-100'
                }`}
              >
                {/* Shared Layout Active Background Pill */}
                {isActive && (
                  <motion.div
                    layoutId="sidebarActivePill"
                    transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                    className="absolute inset-0 rounded-xl bg-gradient-to-r from-purple-500/20 via-purple-500/10 to-transparent border border-purple-500/30 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06)]"
                  />
                )}

                {/* Subtle Left Active Indicator Bar */}
                {isActive && (
                  <motion.div
                    layoutId="sidebarActiveBar"
                    transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                    className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-purple-400 shadow-[0_0_10px_rgba(168,85,247,0.8)]"
                  />
                )}

                {/* Hover Background */}
                {!isActive && isHovered && (
                  <motion.div
                    layoutId="sidebarHoverPill"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.15 }}
                    className="absolute inset-0 rounded-xl bg-zinc-900/80"
                  />
                )}

                {/* Icon with subtle hover micro-response */}
                <motion.span
                  animate={{
                    scale: isHovered ? 1.1 : 1,
                    rotate: isHovered && !isActive ? -4 : 0,
                  }}
                  transition={{ duration: 0.18 }}
                  className={`relative z-10 flex items-center justify-center shrink-0 ${
                    isActive
                      ? 'text-purple-400'
                      : 'text-zinc-400 group-hover:text-zinc-200'
                  }`}
                >
                  <Icon className="w-[18px] h-[18px]" />
                </motion.span>

                {/* Label */}
                <AnimatePresence initial={false}>
                  {!collapsed && (
                    <motion.span
                      initial={{ opacity: 0, width: 0 }}
                      animate={{ opacity: 1, width: 'auto' }}
                      exit={{ opacity: 0, width: 0 }}
                      transition={{ duration: 0.2, ease: EASE_PREMIUM }}
                      className="relative z-10 flex-1 text-left truncate"
                    >
                      {item.label}
                    </motion.span>
                  )}
                </AnimatePresence>

                {/* Optional Badge */}
                {!collapsed && item.badge && (
                  <span className="relative z-10 text-[10px] font-medium px-1.5 py-0.5 rounded-md bg-purple-500/20 text-purple-300 border border-purple-500/30">
                    {item.badge}
                  </span>
                )}
              </button>

              {/* Floating Tooltip when Sidebar is Collapsed */}
              <AnimatePresence>
                {collapsed && isHovered && (
                  <motion.div
                    initial={{ opacity: 0, x: -6, scale: 0.96 }}
                    animate={{ opacity: 1, x: 0, scale: 1 }}
                    exit={{ opacity: 0, x: -6, scale: 0.96 }}
                    transition={{ duration: 0.15, ease: EASE_PREMIUM }}
                    className="fixed left-[84px] -mt-9 z-50 px-2.5 py-1.5 rounded-lg bg-zinc-900 text-zinc-100 text-xs font-medium border border-zinc-700/80 shadow-xl pointer-events-none whitespace-nowrap"
                  >
                    {item.label}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          );
        })}
      </nav>

      {/* Bottom Profile Card with Elegant Hover Effect */}
      <div className="p-3 border-t border-zinc-800/70">
        <motion.div
          whileHover={{ backgroundColor: 'rgba(24, 24, 27, 0.95)' }}
          transition={{ duration: 0.2 }}
          className="group relative flex items-center gap-3 p-2.5 rounded-xl border border-transparent hover:border-zinc-800 cursor-pointer overflow-hidden"
        >
          <div className="relative shrink-0">
            <div className="w-9 h-9 rounded-full bg-gradient-to-tr from-purple-600 via-violet-500 to-fuchsia-400 p-[1.5px]">
              <div className="w-full h-full rounded-full bg-zinc-950 flex items-center justify-center text-xs font-bold text-purple-200">
                {initials}
              </div>
            </div>
            <span className="absolute bottom-0 right-0 w-2.5 h-2.5 rounded-full bg-emerald-400 ring-2 ring-zinc-950" />
          </div>

          <AnimatePresence initial={false}>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -6 }}
                transition={{ duration: 0.2 }}
                className="flex-1 min-w-0"
              >
                <p className="text-xs font-semibold text-zinc-100 truncate group-hover:text-purple-200 transition-colors">
                  {displayName}
                </p>
                <p className="text-[11px] text-zinc-500 truncate">
                  {user?.email || 'CodeArena member'}
                </p>
              </motion.div>
            )}
          </AnimatePresence>

          {!collapsed && (
            <ArrowUpRight className="w-3.5 h-3.5 text-zinc-500 group-hover:text-purple-400 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform shrink-0" />
          )}
        </motion.div>
      </div>
    </motion.aside>
  );
}

// ============================================================================
// ANIMATED STAT CARD (Requirement B)
// ============================================================================
function StatCard({ stat, index }) {
  const Icon = stat.icon;
  const [isHovered, setIsHovered] = useState(false);

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: 0.5,
        delay: 0.12 + index * 0.09,
        ease: EASE_PREMIUM,
      }}
      whileHover={{ y: -3 }}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      className="group relative rounded-xl bg-zinc-950/90 border border-zinc-800/80 hover:border-purple-500/45 p-5 transition-colors duration-300 overflow-hidden shadow-[0_4px_24px_-12px_rgba(0,0,0,0.8)]"
    >
      {/* Subtle Purple Radial Spotlight on Hover */}
      <motion.div
        animate={{ opacity: isHovered ? 1 : 0 }}
        transition={{ duration: 0.3 }}
        className="pointer-events-none absolute -inset-px bg-[radial-gradient(280px_circle_at_85%_15%,rgba(168,85,247,0.14),transparent_70%)]"
      />

      <div className="relative z-10 flex items-center justify-between mb-3">
        <span className="text-xs font-medium text-zinc-400 group-hover:text-zinc-300 transition-colors">
          {stat.label}
        </span>

        {/* Interactive Icon Container */}
        <motion.div
          animate={{
            scale: isHovered ? 1.1 : 1,
            rotate: isHovered ? 6 : 0,
          }}
          transition={{ type: 'spring', stiffness: 400, damping: 22 }}
          className={`w-8 h-8 rounded-lg bg-gradient-to-br ${stat.accent} border border-purple-500/20 flex items-center justify-center text-purple-400 shadow-[0_0_15px_-3px_rgba(168,85,247,0.3)]`}
        >
          <Icon className="w-4 h-4" />
        </motion.div>
      </div>

      <div className="relative z-10 mb-3">
        <div className="text-2xl sm:text-3xl font-bold text-zinc-50">
          {typeof stat.value === 'number' ? (
            <AnimatedCounter value={stat.value} duration={1.15} />
          ) : (
            <span className="text-lg">{stat.value}</span>
          )}
        </div>
      </div>
      <p className="relative z-10 text-[11px] text-zinc-500">{stat.description}</p>
    </motion.div>
  );
}

// ============================================================================
// ACTIVITY HEATMAP (Requirement D)
// ============================================================================
function ActivityHeatmap({ submissions, loading, error }) {
  const weeks = useMemo(() => {
    const countsByDate = new Map();
    submissions.forEach((submission) => {
      if (!submission.created_at) return;
      const date = new Date(submission.created_at);
      if (Number.isNaN(date.getTime())) return;
      date.setHours(0, 0, 0, 0);
      const dateKey = date.getTime();
      countsByDate.set(dateKey, (countsByDate.get(dateKey) || 0) + 1);
    });

    const today = new Date();
    today.setHours(0, 0, 0, 0);
    return Array.from({ length: 24 }, (_, weekIndex) =>
      Array.from({ length: 7 }, (_, dayIndex) => {
        const daysAgo = (23 - weekIndex) * 7 + (6 - dayIndex);
        const date = new Date(today);
        date.setDate(today.getDate() - daysAgo);
        const count = countsByDate.get(date.getTime()) || 0;
        const level = count === 0 ? 0 : count === 1 ? 1 : count <= 3 ? 2 : count <= 6 ? 3 : 4;
        return {
          id: date.getTime(),
          dateStr: date.toLocaleDateString('en-IN', {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
          }),
          count,
          level,
        };
      })
    );
  }, [submissions]);
  const total = weeks.flat().reduce((sum, day) => sum + day.count, 0);

  const getLevelClasses = (level) => {
    switch (level) {
      case 0:
        return 'bg-zinc-900/90 border-zinc-800/80';
      case 1:
        return 'bg-purple-950/80 border-purple-800/50';
      case 2:
        return 'bg-purple-800/75 border-purple-600/50';
      case 3:
        return 'bg-purple-600/90 border-purple-400/60 shadow-[0_0_8px_rgba(168,85,247,0.35)]';
      default:
        return 'bg-purple-400 border-purple-200/80 shadow-[0_0_12px_rgba(192,132,252,0.65)]';
    }
  };

  return (
    <motion.section
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55, delay: 0.35, ease: EASE_PREMIUM }}
      className="relative rounded-xl bg-zinc-950/90 border border-zinc-800/80 p-5"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
            <Calendar className="w-3.5 h-3.5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Submission Activity</h2>
            <p className="text-xs text-zinc-500">
              {loading ? 'Loading your submissions...' : error ? 'Activity unavailable' : `${total} submissions across the last 24 weeks`}
            </p>
          </div>
        </div>
      </div>

      {loading ? (
        <p className="py-8 text-center text-sm text-zinc-500">Loading submission activity...</p>
      ) : error ? (
        <p role="alert" className="py-8 text-center text-sm text-rose-300">{error}</p>
      ) : submissions.length === 0 ? (
        <p className="py-8 text-center text-sm text-zinc-500">
          Your activity will appear here after your first submission.
        </p>
      ) : (
        <>
          <div className="flex items-center justify-end gap-1.5 text-[11px] text-zinc-500 mb-3">
            <span>Less</span>
            {[0, 1, 2, 3, 4].map((level) => (
              <span
                key={level}
                className={`w-3 h-3 rounded-[3px] border ${getLevelClasses(level)}`}
              />
            ))}
            <span>More</span>
          </div>
          <div className="relative overflow-x-auto pb-1">
            <div className="inline-flex gap-1.5 min-w-full justify-between">
              {weeks.map((week, weekIndex) => (
                <div key={weekIndex} className="flex flex-col gap-1.5">
                  {week.map((day) => (
                    <div
                      key={day.id}
                      title={`${day.count} ${day.count === 1 ? 'submission' : 'submissions'} on ${day.dateStr}`}
                      className={`w-3.5 h-3.5 sm:w-4 sm:h-4 rounded-[4px] border ${getLevelClasses(day.level)}`}
                    />
                  ))}
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </motion.section>
  );
}

// ============================================================================
// PERFORMANCE ANALYTICS PLACEHOLDERS
// ============================================================================
function AnalyticsSection() {
  const analytics = [
    {
      title: 'Rating Trajectory',
      description: 'Contest rating history will be available when contests are implemented.',
      icon: TrendingUp,
    },
    {
      title: 'Problems by Topic',
      description: 'Topic breakdowns will be available as problem analytics are developed.',
      icon: BarChart3,
    },
    {
      title: 'Difficulty Split',
      description: 'Difficulty analytics will appear when supported by submission data.',
      icon: Target,
    },
  ];

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-base font-semibold text-zinc-100">Performance Analytics</h2>
        <p className="text-xs text-zinc-500">Personal performance breakdowns are not available yet.</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {analytics.map(({ title, description, icon: Icon }) => (
          <div
            key={title}
            className="min-h-44 rounded-xl bg-zinc-950/90 border border-zinc-800/80 p-5 flex flex-col"
          >
            <div className="flex items-center justify-between">
              <Icon className="w-4 h-4 text-purple-400" />
              <span className="rounded-full border border-purple-500/25 bg-purple-500/10 px-2 py-0.5 text-[10px] font-medium text-purple-300">
                Coming Soon
              </span>
            </div>
            <h3 className="mt-5 text-sm font-medium text-zinc-200">{title}</h3>
            <p className="mt-1 text-xs leading-relaxed text-zinc-500">{description}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
// ============================================================================
// PROBLEM CATALOG & RECENT SUBMISSIONS
// ============================================================================
function BottomWorkspaceGrid({
  onSolveToast,
  submissions,
  submissionsLoading,
  submissionsError,
}) {
  const [problems, setProblems] = useState([]);
  const [solvingId, setSolvingId] = useState(null);
  const [selectedProblem, setSelectedProblem] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [difficultyFilter, setDifficultyFilter] = useState('All');
  const [loadingProblems, setLoadingProblems] = useState(true);
  const [problemError, setProblemError] = useState('');

  useEffect(() => {
    getProblems()
      .then(setProblems)
      .catch((error) => setProblemError(error.message))
      .finally(() => setLoadingProblems(false));
  }, []);

  const toggleBookmark = (id) => {
    setProblems((prev) =>
      prev.map((p) => (p.id === id ? { ...p, bookmarked: !p.bookmarked } : p))
    );
  };

  const handleSolve = async (problem) => {
    setSolvingId(problem.id);
    try {
      const details = await getProblem(problem.id);
      setSelectedProblem(details);
      onSolveToast(details);
    } catch (error) {
      setProblemError(error.message);
    } finally {
      setSolvingId(null);
    }
  };

  const filteredProblems = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return problems.filter((problem) => {
      const matchesDifficulty =
        difficultyFilter === 'All' || problem.difficulty === difficultyFilter;
      const matchesSearch =
        !query ||
        problem.title.toLowerCase().includes(query) ||
        String(problem.id).includes(query);
      return matchesDifficulty && matchesSearch;
    });
  }, [problems, searchQuery, difficultyFilter]);

  const problemTitlesById = new Map(
    problems.map((problem) => [problem.id, problem.title])
  );
  const recentSubmissions = [...submissions]
    .sort(
      (a, b) =>
        new Date(b.created_at || 0).getTime() -
        new Date(a.created_at || 0).getTime()
    )
    .slice(0, 5);

  const getDifficultyStyle = (diff) => {
    switch (diff) {
      case 'Easy':
        return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/25 group-hover:bg-emerald-500/15';
      case 'Medium':
        return 'bg-amber-500/10 text-amber-400 border-amber-500/25 group-hover:bg-amber-500/15';
      case 'Hard':
        return 'bg-rose-500/10 text-rose-400 border-rose-500/25 group-hover:bg-rose-500/15';
      default:
        return 'bg-zinc-800 text-zinc-300 border-zinc-700';
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      {/* Recommended Problems (Viewport Triggered) */}
      <motion.section
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.15 }}
        transition={{ duration: 0.55, ease: EASE_PREMIUM }}
        className="lg:col-span-7 rounded-xl bg-zinc-950/90 border border-zinc-800/80 p-5"
      >
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
              <Code2 className="w-3.5 h-3.5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-zinc-100">
                Explore Problems
              </h2>
              <p className="text-xs text-zinc-500">
                Search and filter coding problems from CodeArena.
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2 mb-3">
          <label className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-zinc-500" />
            <input
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search problems..."
              className="w-full rounded-lg border border-zinc-800 bg-zinc-950 py-2 pl-9 pr-3 text-xs text-zinc-100 placeholder-zinc-600 outline-none focus:border-purple-500/50"
            />
          </label>
          <select
            value={difficultyFilter}
            onChange={(event) => setDifficultyFilter(event.target.value)}
            className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs text-zinc-300 outline-none focus:border-purple-500/50"
            aria-label="Filter by difficulty"
          >
            <option>All</option>
            <option>Easy</option>
            <option>Medium</option>
            <option>Hard</option>
          </select>
        </div>

        {problemError && (
          <p className="mb-3 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {problemError}
          </p>
        )}

        {loadingProblems && (
          <div className="py-8 text-center text-xs text-zinc-500">
            Loading problems...
          </div>
        )}

        {!loadingProblems && filteredProblems.length === 0 && (
          <div className="py-8 text-center text-xs text-zinc-500">
            No problems match the current filters.
          </div>
        )}

        <div className="space-y-2.5">
          {filteredProblems.slice(0, 10).map((prob, idx) => (
            <motion.div
              key={prob.id}
              initial={{ opacity: 0, y: 12 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{
                duration: 0.45,
                delay: idx * 0.08,
                ease: EASE_PREMIUM,
              }}
              whileHover={{ y: -2 }}
              className="group flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 rounded-xl bg-zinc-900/50 hover:bg-zinc-900/95 border border-zinc-800/70 hover:border-purple-500/35 transition-colors duration-200"
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-mono text-zinc-500">
                    {prob.id}
                  </span>
                  <h3 className="text-sm font-medium text-zinc-100 group-hover:text-purple-200 transition-colors truncate">
                    {prob.title}
                  </h3>
                  <span
                    className={`text-[11px] font-medium px-2 py-0.5 rounded-md border transition-colors duration-200 ${getDifficultyStyle(
                      prob.difficulty
                    )}`}
                  >
                    {prob.difficulty}
                  </span>
                </div>

                <div className="flex items-center gap-2 flex-wrap text-[11px] text-zinc-500">
                  {(prob.tags || []).map((tag) => (
                    <span
                      key={tag}
                      className="px-2 py-0.5 rounded bg-zinc-950 border border-zinc-800 text-zinc-400"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </div>

              <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
                {/* Animated Bookmark Button */}
                <motion.button
                  onClick={() => toggleBookmark(prob.id)}
                  whileHover={{ scale: 1.12 }}
                  whileTap={{ scale: 0.85 }}
                  aria-label="Bookmark problem"
                  className={`p-2 rounded-lg border transition-colors ${
                    prob.bookmarked
                      ? 'bg-purple-500/15 border-purple-500/35 text-purple-400'
                      : 'bg-zinc-950 border-zinc-800 text-zinc-500 hover:text-zinc-200'
                  }`}
                >
                  <motion.div
                    animate={{
                      scale: prob.bookmarked ? [1, 1.28, 1] : 1,
                    }}
                    transition={{ duration: 0.28 }}
                  >
                    <Bookmark
                      className={`w-3.5 h-3.5 ${
                        prob.bookmarked ? 'fill-purple-400' : ''
                      }`}
                    />
                  </motion.div>
                </motion.button>

                {/* Tactile Solve CTA */}
                <TactileButton
                  variant="primary"
                  loading={solvingId === prob.id}
                  onClick={() => handleSolve(prob)}
                  className="px-3.5 py-1.5 text-xs"
                >
                  {solvingId !== prob.id && <Play className="w-3 h-3 fill-current" />}
                  <span>{solvingId === prob.id ? 'Launching' : 'Solve'}</span>
                </TactileButton>
              </div>
            </motion.div>
          ))}
        </div>

      </motion.section>

      {/* Recent Activity Feed (Viewport Triggered) */}
      <motion.section
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.15 }}
        transition={{ duration: 0.55, delay: 0.1, ease: EASE_PREMIUM }}
        className="lg:col-span-5 rounded-xl bg-zinc-950/90 border border-zinc-800/80 p-5"
      >
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
              <History className="w-3.5 h-3.5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-zinc-100">
                Recent Submissions
              </h2>
              <p className="text-xs text-zinc-500">Your latest submissions</p>
            </div>
          </div>
        </div>

        {submissionsLoading ? (
          <p className="py-8 text-center text-xs text-zinc-500">Loading submissions...</p>
        ) : submissionsError ? (
          <p role="alert" className="py-8 text-center text-xs text-rose-300">
            {submissionsError}
          </p>
        ) : recentSubmissions.length === 0 ? (
          <p className="py-8 text-center text-xs text-zinc-500">
            You haven’t submitted any solutions yet.
          </p>
        ) : (
          <div className="space-y-2.5">
            {recentSubmissions.map((submission, idx) => {
              const isAccepted = submission.status === 'Accepted';
              const statusClass =
                submission.status === 'Accepted'
                  ? 'border-emerald-500/25 bg-emerald-500/10 text-emerald-400'
                  : submission.status === 'Compilation Error'
                    ? 'border-amber-500/25 bg-amber-500/10 text-amber-400'
                    : submission.status === 'Time Limit Exceeded'
                      ? 'border-orange-500/25 bg-orange-500/10 text-orange-400'
                      : ['Wrong Answer', 'Runtime Error'].includes(submission.status)
                        ? 'border-rose-500/25 bg-rose-500/10 text-rose-400'
                        : 'border-zinc-700 bg-zinc-800/50 text-zinc-300';
              const submittedAt = submission.created_at
                ? new Date(submission.created_at)
                : null;

              return (
                <motion.div
                  key={submission.id}
                  initial={{ opacity: 0, x: 10 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: true }}
                  transition={{
                    duration: 0.42,
                    delay: idx * 0.08,
                    ease: EASE_PREMIUM,
                  }}
                  className="flex items-center justify-between gap-3 p-3 rounded-xl bg-zinc-900/40 hover:bg-zinc-900/80 border border-zinc-800/70 transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-zinc-100 truncate">
                      {problemTitlesById.get(submission.problem_id) ||
                        `Problem #${submission.problem_id}`}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-zinc-500">
                      <span className={`rounded-md border px-1.5 py-0.5 ${statusClass}`}>
                        {submission.status}
                      </span>
                      <span className="font-mono text-zinc-400">
                        {submission.language}
                      </span>
                      <span>
                        {submittedAt && !Number.isNaN(submittedAt.getTime())
                          ? submittedAt.toLocaleString('en-IN')
                          : '—'}
                      </span>
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <span className="text-[10px] text-zinc-500">Runtime</span>
                    <span className="text-xs font-mono text-zinc-200 block">
                      {submission.execution_time == null
                        ? '—'
                        : `${submission.execution_time} s`}
                    </span>
                  </div>
                </motion.div>
              );
            })}
          </div>
        )}
      </motion.section>
      {selectedProblem && (
        <ProblemEditor
          key={selectedProblem.id}
          problem={selectedProblem}
          onClose={() => setSelectedProblem(null)}
        />
      )}
    </div>
  );
}

function ProblemsPage({ onSolveToast, submissions, submissionsLoading, submissionsError }) {
  return (
    <motion.div
      key="problems-view"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: EASE_PREMIUM }}
      className="space-y-5"
    >
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-50">
          Problems
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Browse, search, and solve coding challenges from the CodeArena database.
        </p>
      </div>
      <BottomWorkspaceGrid
        onSolveToast={onSolveToast}
        submissions={submissions}
        submissionsLoading={submissionsLoading}
        submissionsError={submissionsError}
      />
    </motion.div>
  );
}

function ComingSoonPage() {
  return (
    <section className="flex min-h-[55vh] flex-col items-center justify-center rounded-2xl border border-zinc-800/80 bg-zinc-950/80 px-6 text-center">
      <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-purple-500/25 bg-purple-500/10 text-purple-300 shadow-[0_0_32px_rgba(168,85,247,0.12)]">
        <Trophy className="h-8 w-8" />
      </div>
      <span className="mb-3 rounded-full border border-purple-500/25 bg-purple-500/10 px-3 py-1 text-[11px] font-medium text-purple-300">
        Under Development
      </span>
      <h1 className="text-2xl font-semibold text-zinc-100">Contests are Coming Soon</h1>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-zinc-400">
        Competitive programming contests, leaderboards, and virtual contests are
        under development. We’ll share more when the feature is ready.
      </p>
    </section>
  );
}

function AnalyticsPage({ submissions, submissionsLoading, submissionsError }) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-50">
          Analytics
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Your submission activity is shown below; performance insights are coming soon.
        </p>
      </div>
      <section aria-label="Daily activity">
        <h2 className="mb-3 text-sm font-semibold text-zinc-200">Daily activity</h2>
        <ActivityHeatmap
          submissions={submissions}
          loading={submissionsLoading}
          error={submissionsError}
        />
      </section>
      <AnalyticsSection />
    </div>
  );
}

function SubmissionsPage() {
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const verdictClasses = {
    Accepted: 'border-emerald-500/25 bg-emerald-500/10 text-emerald-400',
    'Wrong Answer': 'border-rose-500/25 bg-rose-500/10 text-rose-400',
    'Compilation Error': 'border-amber-500/25 bg-amber-500/10 text-amber-400',
    'Time Limit Exceeded': 'border-orange-500/25 bg-orange-500/10 text-orange-400',
    'Runtime Error': 'border-rose-500/25 bg-rose-500/10 text-rose-400',
  };

  useEffect(() => {
    const token = window.localStorage.getItem('codearena.access_token');
    if (!token) {
      setError('Sign in to view your submissions.');
      setLoading(false);
      return;
    }

    Promise.all([getSubmissions(token), getProblems()])
      .then(([submissionData, problems]) => {
        const problemsById = new Map(problems.map((problem) => [problem.id, problem]));
        setSubmissions(
          submissionData.map((submission) => ({
            ...submission,
            problemTitle:
              problemsById.get(submission.problem_id)?.title ??
              `Problem #${submission.problem_id}`,
          }))
        );
      })
      .catch((requestError) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-50">
          Submissions
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Your recent code submissions and execution results.
        </p>
      </div>
      <div className="overflow-hidden rounded-xl border border-zinc-800/80 bg-zinc-950/90">
        {error ? (
          <p role="alert" className="p-5 text-sm text-rose-300">{error}</p>
        ) : loading ? (
          <p className="p-5 text-sm text-zinc-400">Loading submissions...</p>
        ) : submissions.length === 0 ? (
          <p className="p-5 text-sm text-zinc-400">You haven’t submitted any solutions yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[800px] text-left text-sm">
              <thead className="border-b border-zinc-800 bg-zinc-900/60 text-xs uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-4 py-3 font-medium">Submission</th>
                  <th className="px-4 py-3 font-medium">Date &amp; Time</th>
                  <th className="px-4 py-3 font-medium">Problem</th>
                  <th className="px-4 py-3 font-medium">Language</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 text-right font-medium">Runtime</th>
                  <th className="px-4 py-3 text-right font-medium">Memory</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/70 text-zinc-300">
                {submissions.map((submission) => (
                  <tr key={submission.id} className="hover:bg-zinc-900/40">
                    <td className="px-4 py-3 font-mono text-zinc-400">#{submission.id}</td>
                    <td className="px-4 py-3 text-zinc-400">
                      {submission.created_at
                        ? new Date(submission.created_at).toLocaleString('en-IN')
                        : '—'}
                    </td>
                    <td className="px-4 py-3">{submission.problemTitle}</td>
                    <td className="px-4 py-3">{submission.language}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-md border px-2 py-1 text-xs ${
                          verdictClasses[submission.status] ??
                          'border-zinc-700 bg-zinc-800/50 text-zinc-300'
                        }`}
                      >
                        {submission.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {submission.execution_time == null ? '—' : `${submission.execution_time} ms`}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {submission.memory_used == null ? '—' : `${submission.memory_used} MB`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}

function SettingsPage({ theme, setTheme, notificationsEnabled, setNotificationsEnabled }) {
  const toggleClasses = (enabled) =>
    `relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
      enabled ? 'bg-purple-600' : 'bg-zinc-700'
    }`;

  return (
    <section className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-50">
          Settings
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Customize how CodeArena looks and how you receive updates.
        </p>
      </div>

      <div className="divide-y divide-zinc-800/80 rounded-xl border border-zinc-800/80 bg-zinc-950/90">
        <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-sm font-medium text-zinc-100">Appearance</h2>
            <p className="mt-1 text-xs text-zinc-500">Choose day or night mode.</p>
          </div>
          <div className="inline-flex rounded-lg border border-zinc-800 bg-zinc-900 p-1">
            {['light', 'dark'].map((mode) => (
              <button
                type="button"
                key={mode}
                aria-pressed={theme === mode}
                onClick={() => setTheme(mode)}
                className={`rounded-md px-3 py-1.5 text-xs capitalize transition ${
                  theme === mode
                    ? 'bg-purple-600 text-white'
                    : 'text-zinc-400 hover:text-zinc-100'
                }`}
              >
                {mode === 'light' ? 'Day' : 'Night'}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between gap-4 p-5">
          <div>
            <h2 className="text-sm font-medium text-zinc-100">Email notifications</h2>
            <p className="mt-1 text-xs text-zinc-500">
              Save your preference for CodeArena updates.
            </p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={notificationsEnabled}
            aria-label="Email notifications"
            onClick={() => setNotificationsEnabled((enabled) => !enabled)}
            className={toggleClasses(notificationsEnabled)}
          >
            <span
              className={`inline-block h-4 w-4 transform rounded-full bg-white transition ${
                notificationsEnabled ? 'translate-x-6' : 'translate-x-1'
              }`}
            />
          </button>
        </div>
      </div>
    </section>
  );
}

// ============================================================================
// MAIN APPLICATION SHELL
// ============================================================================
export default function App() {
  const [activeTab, setActiveTab] = useState(() => {
    const tab = new URLSearchParams(window.location.search).get('tab');
    return NAV_ITEMS.some((item) => item.id === tab) ? tab : 'dashboard';
  });
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [entranceKey, setEntranceKey] = useState(0);
  const [activeToast, setActiveToast] = useState(null);
  const [commandOpen, setCommandOpen] = useState(false);
  const [allProblems, setAllProblems] = useState([]);
  const [currentUser, setCurrentUser] = useState(null);
  const [dashboardSubmissions, setDashboardSubmissions] = useState([]);
  const [submissionsLoading, setSubmissionsLoading] = useState(true);
  const [submissionsError, setSubmissionsError] = useState('');
  const [commandQuery, setCommandQuery] = useState('');
  const [theme, setTheme] = useState(
    () => window.localStorage.getItem('codearena.dashboard.theme') === 'light' ? 'light' : 'dark'
  );
  const [notificationsEnabled, setNotificationsEnabled] = useState(
    () => window.localStorage.getItem('codearena.email-notifications') !== 'false'
  );

  useEffect(() => {
    window.localStorage.setItem('codearena.dashboard.theme', theme);
  }, [theme]);

  useEffect(() => {
    window.localStorage.setItem(
      'codearena.email-notifications',
      String(notificationsEnabled)
    );
  }, [notificationsEnabled]);

  useEffect(() => {
    getProblems()
      .then(setAllProblems)
      .catch(() => setAllProblems([]));
  }, []);

  useEffect(() => {
    const token = window.localStorage.getItem('codearena.access_token');
    if (!token) {
      setSubmissionsError('Sign in to view dashboard activity.');
      setSubmissionsLoading(false);
      return;
    }

    getCurrentUser(token)
      .then(setCurrentUser)
      .catch(() => setCurrentUser(null));

    getSubmissions(token)
      .then(setDashboardSubmissions)
      .catch((requestError) => setSubmissionsError(requestError.message))
      .finally(() => setSubmissionsLoading(false));
  }, []);

  const handleTabChange = (tab) => {
    setActiveTab(tab);
    const url = new URL(window.location.href);
    if (tab === 'dashboard') {
      url.searchParams.delete('tab');
    } else {
      url.searchParams.set('tab', tab);
    }
    window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`);
  };

  // Keyboard shortcut Cmd+K / Ctrl+K for Command Palette feel
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      } else if (e.key === 'Escape') {
        setCommandOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const triggerReplay = () => {
    setIsLoading(false);
    setEntranceKey((prev) => prev + 1);
  };

  const toggleSkeletonPreview = () => {
    setIsLoading((prev) => {
      const next = !prev;
      if (!next) {
        setEntranceKey((k) => k + 1);
      }
      return next;
    });
  };

  const handleSolveToast = (problem) => {
    setActiveToast(problem);
    setTimeout(() => {
      setActiveToast((current) =>
        current?.id === problem.id ? null : current
      );
    }, 3400);
  };

  const userName = [currentUser?.first_name, currentUser?.second_name]
    .filter(Boolean)
    .join(' ');
  const solvedCount = new Set(
    dashboardSubmissions
      .filter((submission) => submission.status === 'Accepted')
      .map((submission) => submission.problem_id)
  ).size;
  const statsData = [
    {
      id: 'solved',
      label: 'Problems Solved',
      value: submissionsLoading
        ? 'Loading...'
        : submissionsError
          ? 'Unavailable'
          : solvedCount,
      description: submissionsError
        ? 'Submission data unavailable'
        : submissionsLoading
          ? 'Loading submission data...'
          : 'Unique problems with an accepted submission',
      icon: CheckCircle2,
      accent: 'from-purple-500/20 to-violet-500/5',
    },
    {
      id: 'rank',
      label: 'Global Rank',
      value: 'Coming Soon',
      description: 'Ranking data is not available yet.',
      icon: Trophy,
      accent: 'from-indigo-500/20 to-purple-500/5',
    },
    {
      id: 'streak',
      label: 'Current Streak',
      value: 'Coming Soon',
      description: 'Streak tracking is not available yet.',
      icon: Flame,
      accent: 'from-fuchsia-500/20 to-purple-500/5',
    },
    {
      id: 'rating',
      label: 'Contest Rating',
      value: 'Coming Soon',
      description: 'Contest rating is not available yet.',
      icon: TrendingUp,
      accent: 'from-violet-500/20 to-indigo-500/5',
    },
  ];

  return (
    <MotionConfig reducedMotion="user">
      {/* Keyframes for Shimmer Skeleton */}
      <style>{`
        @keyframes shimmer {
          100% {
            transform: translateX(100%);
          }
        }
      `}</style>

      <div
        data-dashboard-theme={theme}
        className="min-h-screen bg-[#050507] text-zinc-100 flex selection:bg-purple-500/30 selection:text-purple-100"
      >
        {/* Subtle Background Architectural Grid & Ambient Glow (Requirement H) */}
        <div
          aria-hidden="true"
          className="fixed inset-0 pointer-events-none z-0 overflow-hidden"
        >
          {/* Subtle architectural dot/grid pattern */}
          <div
            className="absolute inset-0 opacity-[0.22]"
            style={{
              backgroundImage:
                'radial-gradient(rgba(161, 161, 170, 0.22) 1px, transparent 1px)',
              backgroundSize: '24px 24px',
            }}
          />
          {/* Top Radial Purple Glow behind Welcome Section */}
          <div className="absolute -top-32 left-1/2 -translate-x-1/2 w-[780px] h-[360px] rounded-full bg-purple-600/12 blur-[120px]" />
          <div className="absolute top-40 right-10 w-[340px] h-[340px] rounded-full bg-violet-600/8 blur-[110px]" />
        </div>

        {/* Collapsible Left Sidebar */}
        <Sidebar
          key={`sidebar-${entranceKey}`}
          activeTab={activeTab}
          setActiveTab={handleTabChange}
          collapsed={sidebarCollapsed}
          setCollapsed={setSidebarCollapsed}
          user={currentUser}
        />

        {/* Main Content Column */}
        <div className="relative z-10 flex-1 flex flex-col min-w-0">
          {/* Top Navbar (Requirement A & G) */}
          <motion.header
            key={`navbar-${entranceKey}`}
            initial={{ opacity: 0, y: -12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: EASE_PREMIUM }}
            className="sticky top-0 z-20 h-16 px-4 sm:px-8 flex items-center justify-between gap-4 bg-[#050507]/80 backdrop-blur-xl border-b border-zinc-800/70"
          >
            {/* Command / Search Trigger */}
            <motion.button
              onClick={() => setCommandOpen(true)}
              whileHover={{ scale: 1.01 }}
              whileTap={{ scale: 0.99 }}
              className="flex items-center justify-between gap-3 w-full max-w-xs px-3 py-1.5 rounded-lg bg-zinc-900/80 hover:bg-zinc-900 border border-zinc-800 hover:border-zinc-700 text-xs text-zinc-400 transition-colors"
            >
              <span className="flex items-center gap-2 truncate">
                <Search className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
                <span className="truncate">Search problems, tags, users...</span>
              </span>
              <kbd className="hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 text-[10px] font-mono text-zinc-400 bg-zinc-950 border border-zinc-800 rounded">
                <Command className="w-2.5 h-2.5" />K
              </kbd>
            </motion.button>

            {/* Interactive Controls: Skeleton Toggle, Replay Entrance, Notifications */}
            <div className="flex items-center gap-2 shrink-0">
              <TactileButton
                variant={isLoading ? 'primary' : 'secondary'}
                onClick={toggleSkeletonPreview}
                className="px-3 py-1.5 text-xs"
                title="Preview shimmer skeleton loading states"
              >
                <Loader2
                  className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`}
                />
                <span className="hidden sm:inline">
                  {isLoading ? 'Exit Skeleton' : 'Skeleton Preview'}
                </span>
              </TactileButton>

              <TactileButton
                variant="secondary"
                onClick={triggerReplay}
                className="px-3 py-1.5 text-xs"
                title="Replay dashboard entrance animations"
              >
                <RotateCcw className="w-3.5 h-3.5 text-purple-400" />
                <span className="hidden sm:inline">Replay Entrance</span>
              </TactileButton>

              <motion.button
                whileHover={{ scale: 1.06 }}
                whileTap={{ scale: 0.94 }}
                className="relative p-2 rounded-lg bg-zinc-900/80 hover:bg-zinc-800 border border-zinc-800 text-zinc-400 hover:text-zinc-100 transition-colors"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-purple-400" />
              </motion.button>
            </div>
          </motion.header>

          {/* Main Dashboard Workspace */}
          <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-8 py-7">
            <AnimatePresence mode="wait">
              {isLoading ? (
                <DashboardSkeleton key="skeleton-view" />
              ) : activeTab === 'problems' ? (
                <ProblemsPage
                  key="problems-view"
                  onSolveToast={handleSolveToast}
                  submissions={dashboardSubmissions}
                  submissionsLoading={submissionsLoading}
                  submissionsError={submissionsError}
                />
              ) : activeTab === 'contests' ? (
                <ComingSoonPage key="contests-view" />
              ) : activeTab === 'analytics' ? (
                <AnalyticsPage
                  key="analytics-view"
                  submissions={dashboardSubmissions}
                  submissionsLoading={submissionsLoading}
                  submissionsError={submissionsError}
                />
              ) : activeTab === 'submissions' ? (
                <SubmissionsPage key="submissions-view" />
              ) : activeTab === 'settings' ? (
                <SettingsPage
                  key="settings-view"
                  theme={theme}
                  setTheme={setTheme}
                  notificationsEnabled={notificationsEnabled}
                  setNotificationsEnabled={setNotificationsEnabled}
                />
              ) : (
                <div key={`dashboard-view-${entranceKey}`} className="space-y-6">
                  {/* Welcome Header (Requirement A & H) */}
                  <motion.div
                    initial={{ opacity: 0, y: 14 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{
                      duration: 0.5,
                      delay: 0.05,
                      ease: EASE_PREMIUM,
                    }}
                    className="flex flex-col sm:flex-row sm:items-end justify-between gap-4"
                  >
                    <div>
                      <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-50">
                        Welcome back{userName ? `, ${userName}` : ''}
                      </h1>
                      <p className="text-sm text-zinc-400 mt-1">
                        Continue exploring problems and tracking your submissions.
                      </p>
                    </div>

                    <TactileButton
                      variant="primary"
                      onClick={() => handleTabChange('problems')}
                      className="px-4 py-2 text-xs self-start sm:self-auto"
                    >
                      <Flame className="w-3.5 h-3.5" />
                      <span>Explore Problems</span>
                    </TactileButton>
                  </motion.div>

                  {/* 4 Animated KPI Stat Cards (Requirement B) */}
                  <section
                    aria-label="Key Performance Statistics"
                    className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
                  >
                    {statsData.map((stat, index) => (
                      <StatCard key={stat.id} stat={stat} index={index} />
                    ))}
                  </section>

                  {/* Activity Contribution Heatmap (Requirement D) */}
                  <ActivityHeatmap
                    submissions={dashboardSubmissions}
                    loading={submissionsLoading}
                    error={submissionsError}
                  />

                  {/* Interactive Analytics Charts (Requirement E) */}
                  <AnalyticsSection />

                  {/* Recommended Problems & Recent Submissions (Requirements F & I) */}
                  <BottomWorkspaceGrid
                    onSolveToast={handleSolveToast}
                    submissions={dashboardSubmissions}
                    submissionsLoading={submissionsLoading}
                    submissionsError={submissionsError}
                  />
                </div>
              )}
            </AnimatePresence>
          </main>
        </div>

        {/* Interactive Command Palette Modal (⌘K) */}
        <AnimatePresence>
          {commandOpen && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18 }}
              onClick={() => setCommandOpen(false)}
              className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-start justify-center pt-24 px-4"
            >
              <motion.div
                initial={{ opacity: 0, scale: 0.96, y: -10 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.96, y: -10 }}
                transition={{ duration: 0.2, ease: EASE_PREMIUM }}
                onClick={(e) => e.stopPropagation()}
                className="w-full max-w-lg rounded-2xl bg-zinc-950 border border-zinc-800 shadow-2xl overflow-hidden"
              >
                <div className="flex items-center gap-3 px-4 py-3.5 border-b border-zinc-800">
                  <Search className="w-4 h-4 text-purple-400" />
                  <input
                    autoFocus
                    type="text"
                    value={commandQuery}
                    onChange={(event) => setCommandQuery(event.target.value)}
                    placeholder="Jump to problem, contest, or command..."
                    className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none"
                  />
                  <button
                    onClick={() => setCommandOpen(false)}
                    className="text-[11px] text-zinc-500 hover:text-zinc-300 px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-800"
                  >
                    ESC
                  </button>
                </div>
                <div className="p-2 space-y-1">
                  {allProblems
                    .filter((problem) => {
                      const query = commandQuery.trim().toLowerCase();
                      return !query ||
                        problem.title.toLowerCase().includes(query) ||
                        String(problem.id).includes(query);
                    })
                    .slice(0, 8)
                    .map((p) => (
                    <button
                      key={p.id}
                      onClick={async () => {
                        setCommandOpen(false);
                        try {
                          const details = await getProblem(p.id);
                          handleSolveToast(details);
                        } catch (error) {
                          handleSolveToast({
                            id: p.id,
                            title: p.title,
                            description: error.message,
                          });
                        }
                      }}
                      className="w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left text-xs hover:bg-zinc-900 transition-colors group"
                    >
                      <span className="flex items-center gap-2.5">
                        <Code2 className="w-3.5 h-3.5 text-purple-400" />
                        <span className="font-mono text-zinc-500">{p.id}</span>
                        <span className="text-zinc-200 font-medium group-hover:text-white">
                          {p.title}
                        </span>
                      </span>
                      <span className="text-zinc-500 group-hover:text-purple-400">
                        Open →
                      </span>
                    </button>
                  ))}
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Non-intrusive Workspace Launch Toast */}
        <AnimatePresence>
          {activeToast && (
            <motion.div
              initial={{ opacity: 0, y: 20, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 16, scale: 0.96 }}
              transition={{ duration: 0.25, ease: EASE_PREMIUM }}
              className="fixed bottom-5 right-5 z-50 flex items-center gap-3 px-4 py-3 rounded-xl bg-zinc-900/95 backdrop-blur-xl border border-purple-500/40 shadow-[0_10px_40px_-10px_rgba(168,85,247,0.4)]"
            >
              <div className="w-8 h-8 rounded-lg bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-400">
                <Terminal className="w-4 h-4" />
              </div>
              <div>
                <p className="text-xs font-semibold text-zinc-100">
                  Editor Environment Ready
                </p>
                <p className="text-[11px] text-zinc-400">
                  Loaded {activeToast.id}: {activeToast.title}
                </p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}