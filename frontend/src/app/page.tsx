"use client";

import { useEffect, useState } from "react";

import {
  Activity,
  ArrowLeft,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Database,
  ExternalLink,
  Grid2X2,
  Layers3,
  LayoutDashboard,
  List,
  Menu,
  Rocket,
  Search,
  Sparkles,
  TrendingUp,
  Trophy,
  X,
} from "lucide-react";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

// ============================================================
// API
// ============================================================

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

// ============================================================
// TYPES
// ============================================================

interface Overview {
  total_products: number;
  top_6000: number;
  surge_foil: number;
  variants: number;
  star_trek: number;
  total_sets: number;
  historical_records: number;
  last_update: string;
  retention_days: number;
}

interface Prices {
  [key: string]: number | string | null;
}

interface Card {
  idProduct: number;
  cardmarket_name: string;
  name: string;
  set_name: string | null;
  collector_number: string | null;
  rarity: string | null;
  image_uri: string | null;
  edhrec_rank: number | null;
  released_at: string | null;
  variant_count: number;
  is_top_6000: boolean;
  is_surge_foil: boolean;
  is_variant: boolean;
  is_star_trek: boolean;
  reserved: boolean;
  finishes: string[] | null;
  prices: Prices | null;
}

interface HistoryRecord {
  date: string;
  trend: number | null;
  low: number | null;
  trend_foil: number | null;
  low_foil: number | null;
}

// ============================================================
// NAVIGATION
// ============================================================

const navigation = [
  {
    id: "overview",
    label: "Market Overview",
    icon: LayoutDashboard,
  },
  {
    id: "cards",
    label: "Card Explorer",
    icon: Search,
  },
  {
    id: "popular",
    label: "Top 6000",
    icon: Trophy,
  },
  {
    id: "surge",
    label: "Surge Foil",
    icon: Sparkles,
  },
  {
    id: "variants",
    label: "Variants",
    icon: Layers3,
  },
  {
    id: "star_trek",
    label: "Star Trek",
    icon: Rocket,
  },
];

const priceMetrics = [
  ["Lowest Price", "low"],
  ["Average Price", "avg"],
  ["Price Trend", "trend"],
  ["Average 1 Day", "avg1"],
  ["Average 7 Days", "avg7"],
  ["Average 30 Days", "avg30"],
];

// ============================================================
// FORMATTERS
// ============================================================

function money(value: unknown) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }

  return new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency: "EUR",
  }).format(value);
}

function number(value?: number | null) {
  if (value === null || value === undefined) {
    return "—";
  }

  return value.toLocaleString("en-GB");
}

// ============================================================
// CARD IMAGE
// ============================================================

function CardImage({ card }: { card: Card }) {
  const [failed, setFailed] = useState(false);

  if (!card.image_uri || failed) {
    return (
      <div
        className="flex aspect-[5/7] w-full flex-col
                      items-center justify-center rounded-xl
                      bg-slate-800 text-slate-500">
        <Layers3 size={35} />
        <span className="mt-3 text-xs">Image unavailable</span>
      </div>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={card.image_uri}
      alt={card.cardmarket_name}
      loading="lazy"
      onError={() => setFailed(true)}
      className="aspect-[5/7] w-full rounded-xl
                 object-contain"
    />
  );
}

// ============================================================
// MAIN APPLICATION
// ============================================================

export default function Home() {
  const [section, setSection] = useState("overview");
  const [collapsed, setCollapsed] = useState(false);

  const [overview, setOverview] = useState<Overview | null>(null);

  const [cards, setCards] = useState<Card[]>([]);
  const [selectedCard, setSelectedCard] = useState<Card | null>(null);

  const [history, setHistory] = useState<HistoryRecord[]>([]);

  const [historyDays, setHistoryDays] = useState(90);

  const [search, setSearch] = useState("");
  const [rarity, setRarity] = useState("");
  const [sortBy, setSortBy] = useState("popularity");
  const [order, setOrder] = useState("asc");

  const [view, setView] = useState("gallery");

  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const [loading, setLoading] = useState(true);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");

  const pageSize = 24;

  // ==========================================================
  // LOAD OVERVIEW
  // ==========================================================

  useEffect(() => {
    fetch(`${API}/api/market/overview`)
      .then((response) => {
        if (!response.ok) {
          throw new Error("API unavailable");
        }
        return response.json();
      })
      .then((data) => {
        setOverview(data);
        setConnected(true);
      })
      .catch(() => {
        setConnected(false);
      });
  }, []);

  // ==========================================================
  // LOAD CARDS
  // ==========================================================

  useEffect(() => {
    const controller = new AbortController();

    const timeout = setTimeout(async () => {
      setLoading(true);
      setError("");

      const params = new URLSearchParams({
        page: String(page),
        limit: String(pageSize),
        sort_by: sortBy,
        order: order,
      });

      if (search) params.set("search", search);
      if (rarity) params.set("rarity", rarity);

      if (section === "overview" || section === "popular") {
        params.set("popular", "true");
      }

      if (section === "surge") {
        params.set("surge", "true");
      }

      if (section === "variants") {
        params.set("variant", "true");
      }

      if (section === "star_trek") {
        params.set("star_trek", "true");
      }

      try {
        const response = await fetch(`${API}/api/cards?${params}`, {
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error("Could not load cards");
        }

        const data = await response.json();

        setCards(data.items);
        setTotal(data.total);
        setTotalPages(data.total_pages);
        setConnected(true);
      } catch (error) {
        if (!controller.signal.aborted) {
          setError("Unable to load cards. Check your FastAPI server.");
          setConnected(false);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }, 350);

    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [section, search, rarity, sortBy, order, page]);

  // ==========================================================
  // LOAD PRICE HISTORY
  // ==========================================================

  const selectedId = selectedCard?.idProduct;

  useEffect(() => {
    if (!selectedId) return;

    const controller = new AbortController();

    setHistory([]);

    fetch(`${API}/api/cards/${selectedId}/history?days=${historyDays}`, {
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error("History unavailable");
        }
        return response.json();
      })
      .then((data) => {
        setHistory(data.history || []);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setHistory([]);
        }
      });

    return () => controller.abort();
  }, [selectedId, historyDays]);

  // ==========================================================
  // NAVIGATION HANDLER
  // ==========================================================

  function navigate(id: string) {
    setSection(id);
    setPage(1);
    setSearch("");
    setRarity("");
    setSelectedCard(null);

    setSortBy(id === "overview" || id === "popular" ? "popularity" : "name");

    setOrder("asc");
  }

  const title =
    navigation.find((item) => item.id === section)?.label || "Market Overview";

  const stats = [
    {
      label: "Tracked Products",
      value: overview?.total_products,
      icon: Database,
      color: "text-blue-400",
    },
    {
      label: "Popular Cards",
      value: overview?.top_6000,
      icon: Trophy,
      color: "text-amber-400",
    },
    {
      label: "Surge Foil",
      value: overview?.surge_foil,
      icon: Sparkles,
      color: "text-purple-400",
    },
    {
      label: "Variants",
      value: overview?.variants,
      icon: Layers3,
      color: "text-emerald-400",
    },
    {
      label: "Star Trek",
      value: overview?.star_trek,
      icon: Rocket,
      color: "text-cyan-400",
    },
  ];

  // ==========================================================
  // LAYOUT
  // ==========================================================

  return (
    <div className="min-h-screen bg-[#090e17] text-slate-200">
      {/* SIDEBAR */}

      <aside
        className={`fixed left-0 top-0 z-30 flex h-screen
          flex-col border-r border-slate-800
          bg-[#0d1420] transition-all duration-200
          ${collapsed ? "w-20" : "w-64"}`}>
        <div
          className="flex h-20 items-center
                        gap-3 border-b border-slate-800 px-5">
          <div
            className="rounded-xl bg-emerald-500/10 p-2
                          text-emerald-400">
            <Layers3 size={25} />
          </div>

          {!collapsed && (
            <div>
              <h1 className="text-sm font-bold tracking-widest">
                MTG INTELLIGENCE
              </h1>
              <p
                className="mt-1 text-[10px] tracking-wider
                            text-slate-500">
                MARKET ANALYTICS
              </p>
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-3">
          {!collapsed && (
            <p
              className="px-3 pb-3 pt-5 text-[10px]
                          font-semibold tracking-widest
                          text-slate-500">
              MARKET INTELLIGENCE
            </p>
          )}

          {navigation.map((item) => {
            const Icon = item.icon;
            const active = section === item.id;

            return (
              <button
                key={item.id}
                onClick={() => navigate(item.id)}
                title={item.label}
                className={`mb-1 flex w-full items-center
                  gap-3 rounded-lg px-3 py-3 text-left
                  text-sm transition
                  ${
                    active
                      ? "bg-emerald-500/10 text-emerald-400"
                      : "text-slate-400 hover:bg-slate-800"
                  }`}>
                <Icon size={19} />
                {!collapsed && item.label}
              </button>
            );
          })}
        </div>

        <div className="border-t border-slate-800 p-4">
          {!collapsed && (
            <div
              className="mb-5 rounded-xl
                            border border-slate-800 p-3">
              <div className="flex items-center gap-2 text-xs">
                <span
                  className={`h-2 w-2 rounded-full ${
                    connected ? "bg-emerald-400" : "bg-red-400"
                  }`}
                />

                {connected ? "Database connected" : "Connecting to API"}
              </div>

              <p className="mt-2 text-xs text-slate-500">
                90-day price history
              </p>
            </div>
          )}

          <button
            onClick={() => setCollapsed(!collapsed)}
            className="flex w-full items-center justify-center
                       gap-2 rounded-lg p-2 text-slate-400
                       hover:bg-slate-800">
            {collapsed ? <ChevronRight /> : <ChevronLeft />}
            {!collapsed && <span className="text-sm">Collapse sidebar</span>}
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT */}

      <main
        className={`transition-all duration-200
          ${collapsed ? "ml-20" : "ml-64"}`}>
        {/* HEADER */}

        <header
          className="sticky top-0 z-20 flex h-20
                           items-center justify-between
                           border-b border-slate-800
                           bg-[#090e17]/95 px-6 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setCollapsed(!collapsed)}
              className="text-slate-400">
              <Menu size={21} />
            </button>

            <span className="text-sm text-slate-500">Market / {title}</span>
          </div>

          <div className="flex items-center gap-3">
            <Activity size={17} className="text-emerald-400" />

            <span className="text-xs text-slate-400">
              Last update: {overview?.last_update?.slice(0, 10) || "—"}
            </span>
          </div>
        </header>

        <div className="p-6">
          {/* PAGE TITLE */}

          <div className="mb-7">
            <h2
              className="text-3xl font-semibold
                           tracking-tight text-white">
              {title}
            </h2>

            <p className="mt-2 text-sm text-slate-500">
              Magic: The Gathering market data and price analytics.
            </p>
          </div>

          {/* MARKET STATISTICS */}

          {section === "overview" && (
            <div
              className="mb-8 grid grid-cols-2 gap-4
                            xl:grid-cols-5">
              {stats.map((stat) => {
                const Icon = stat.icon;

                return (
                  <div
                    key={stat.label}
                    className="rounded-xl border border-slate-800
                               bg-[#101927] p-5">
                    <div
                      className="flex items-center
                                    justify-between gap-2">
                      <span className="text-xs text-slate-400">
                        {stat.label}
                      </span>

                      <Icon size={18} className={stat.color} />
                    </div>

                    <p
                      className="mt-4 text-3xl font-semibold
                                  tracking-tight text-white">
                      {number(stat.value)}
                    </p>
                  </div>
                );
              })}
            </div>
          )}

          {/* SEARCH AND FILTERS */}

          <div
            className="mb-5 rounded-xl border
                          border-slate-800 bg-[#101927] p-4">
            <div className="flex flex-wrap items-center gap-3">
              <div
                className="flex min-w-[180px] flex-1
                              items-center gap-3 rounded-lg
                              border border-slate-700
                              bg-[#090e17] px-4 py-3">
                <Search size={18} className="text-slate-500" />

                <input
                  value={search}
                  placeholder="Search cards..."
                  onChange={(event) => {
                    setSearch(event.target.value);
                    setPage(1);
                  }}
                  className="w-full bg-transparent text-sm
                             outline-none placeholder:text-slate-600"
                />
              </div>

              <select
                value={rarity}
                onChange={(event) => {
                  setRarity(event.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-700
                           bg-[#090e17] px-3 py-3 text-sm">
                <option value="">All rarities</option>
                <option value="common">Common</option>
                <option value="uncommon">Uncommon</option>
                <option value="rare">Rare</option>
                <option value="mythic">Mythic</option>
              </select>

              <select
                value={sortBy}
                onChange={(event) => {
                  setSortBy(event.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-700
                           bg-[#090e17] px-3 py-3 text-sm">
                <option value="name">Name</option>
                <option value="price">Price Trend</option>
                <option value="foil_price">Foil Trend</option>
                <option value="popularity">Popularity</option>
                <option value="release_date">Release date</option>
              </select>

              <select
                value={order}
                onChange={(event) => {
                  setOrder(event.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-700
                           bg-[#090e17] px-3 py-3 text-sm">
                <option value="asc">Ascending</option>
                <option value="desc">Descending</option>
              </select>

              <div
                className="flex rounded-lg border
                              border-slate-700 p-1">
                <button
                  onClick={() => setView("gallery")}
                  className={`rounded-md p-2 ${
                    view === "gallery"
                      ? "bg-emerald-500/15 text-emerald-400"
                      : "text-slate-500"
                  }`}>
                  <Grid2X2 size={18} />
                </button>

                <button
                  onClick={() => setView("table")}
                  className={`rounded-md p-2 ${
                    view === "table"
                      ? "bg-emerald-500/15 text-emerald-400"
                      : "text-slate-500"
                  }`}>
                  <List size={18} />
                </button>
              </div>
            </div>
          </div>

          {/* RESULTS HEADER */}

          <div className="mb-4 flex items-center justify-between">
            <p className="text-sm text-slate-400">{number(total)} products</p>

            <p className="text-xs text-slate-500">
              Page {page} of {Math.max(totalPages, 1)}
            </p>
          </div>

          {/* LOADING / ERROR */}

          {error && (
            <div
              className="mb-5 rounded-lg border
                            border-red-500/30 bg-red-500/10
                            p-4 text-sm text-red-400">
              {error}
            </div>
          )}

          {loading && (
            <div className="py-20 text-center text-slate-500">
              Loading market data...
            </div>
          )}

          {!loading && !error && cards.length === 0 && (
            <div className="py-20 text-center text-slate-500">
              No cards found.
            </div>
          )}

          {/* CARD GALLERY */}

          {!loading && !error && view === "gallery" && (
            <div
              className="grid grid-cols-2 gap-4
                            lg:grid-cols-3 xl:grid-cols-4
                            2xl:grid-cols-6">
              {cards.map((card) => (
                <button
                  key={card.idProduct}
                  onClick={() => {
                    setSelectedCard(card);
                    setHistoryDays(90);
                  }}
                  className="group rounded-xl border
                             border-slate-800 bg-[#101927]
                             p-3 text-left transition
                             hover:-translate-y-1
                             hover:border-emerald-500/50">
                  <CardImage card={card} />

                  <div className="mt-3">
                    <h3
                      className="truncate text-sm font-semibold
                                   text-white">
                      {card.cardmarket_name}
                    </h3>

                    <p
                      className="mt-1 truncate text-xs
                                  text-slate-500">
                      {card.set_name || "Unknown set"}
                    </p>

                    <p
                      className="mt-1 text-xs capitalize
                                  text-slate-400">
                      #{card.collector_number || "—"}
                      {" · "}
                      {card.rarity || "Unknown rarity"}
                    </p>

                    <div className="mt-3 flex flex-wrap gap-1">
                      {card.is_surge_foil && (
                        <span
                          className="rounded bg-purple-500/10
                                         px-2 py-1 text-[10px]
                                         text-purple-400">
                          Surge Foil
                        </span>
                      )}

                      {card.is_star_trek && (
                        <span
                          className="rounded bg-cyan-500/10
                                         px-2 py-1 text-[10px]
                                         text-cyan-400">
                          Star Trek
                        </span>
                      )}
                    </div>

                    <div
                      className="mt-4 space-y-2 border-t
                                    border-slate-800 pt-3">
                      <div
                        className="flex justify-between
                                      text-xs">
                        <span className="text-slate-500">Lowest</span>
                        <span>{money(card.prices?.low)}</span>
                      </div>

                      <div
                        className="flex justify-between
                                      text-xs">
                        <span className="text-slate-500">Trend</span>
                        <span
                          className="font-semibold
                                         text-emerald-400">
                          {money(card.prices?.trend)}
                        </span>
                      </div>

                      <div
                        className="flex justify-between
                                      text-xs">
                        <span className="text-slate-500">Foil Trend</span>
                        <span className="text-purple-400">
                          {money(card.prices?.["trend-foil"])}
                        </span>
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}

          {/* FINANCIAL TABLE */}

          {!loading && !error && view === "table" && (
            <div
              className="overflow-x-auto rounded-xl
                            border border-slate-800
                            bg-[#101927]">
              <table className="w-full text-left text-sm">
                <thead
                  className="border-b border-slate-800
                                  bg-[#0d1420] text-xs
                                  text-slate-400">
                  <tr>
                    {[
                      "Card",
                      "Set",
                      "Number",
                      "Rarity",
                      "Lowest",
                      "Trend",
                      "AVG 7D",
                      "AVG 30D",
                      "Foil Trend",
                    ].map((label) => (
                      <th key={label} className="whitespace-nowrap px-4 py-4">
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {cards.map((card) => (
                    <tr
                      key={card.idProduct}
                      onClick={() => setSelectedCard(card)}
                      className="cursor-pointer border-b
                                 border-slate-800/60
                                 hover:bg-slate-800/50">
                      <td className="min-w-[220px] px-4 py-3">
                        <div className="flex items-center gap-3">
                          <div className="w-10 shrink-0">
                            <CardImage card={card} />
                          </div>

                          <div>
                            <p className="font-medium text-white">
                              {card.cardmarket_name}
                            </p>
                            <p className="text-xs text-slate-500">
                              ID {card.idProduct}
                            </p>
                          </div>
                        </div>
                      </td>

                      <td
                        className="min-w-[160px] px-4 py-3
                                     text-slate-400">
                        {card.set_name || "—"}
                      </td>

                      <td className="px-4 py-3">
                        {card.collector_number || "—"}
                      </td>

                      <td className="px-4 py-3 capitalize">
                        {card.rarity || "—"}
                      </td>

                      <td className="px-4 py-3">{money(card.prices?.low)}</td>

                      <td
                        className="px-4 py-3 font-semibold
                                     text-emerald-400">
                        {money(card.prices?.trend)}
                      </td>

                      <td className="px-4 py-3">{money(card.prices?.avg7)}</td>

                      <td className="px-4 py-3">{money(card.prices?.avg30)}</td>

                      <td className="px-4 py-3 text-purple-400">
                        {money(card.prices?.["trend-foil"])}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* PAGINATION */}

          <div
            className="mt-8 flex items-center
                          justify-center gap-4">
            <button
              disabled={page <= 1 || loading}
              onClick={() => setPage(page - 1)}
              className="flex items-center gap-2 rounded-lg
                         border border-slate-700 px-4 py-2
                         text-sm disabled:opacity-30">
              <ArrowLeft size={16} />
              Previous
            </button>

            <span className="text-sm text-slate-400">
              {page} / {Math.max(totalPages, 1)}
            </span>

            <button
              disabled={page >= totalPages || loading}
              onClick={() => setPage(page + 1)}
              className="flex items-center gap-2 rounded-lg
                         border border-slate-700 px-4 py-2
                         text-sm disabled:opacity-30">
              Next
              <ArrowRight size={16} />
            </button>
          </div>
        </div>
      </main>

      {/* CARD DETAILS MODAL */}

      {selectedCard && (
        <div
          className="fixed inset-0 z-50 flex items-center
                     justify-center bg-black/75 p-4
                     backdrop-blur-sm"
          onClick={() => setSelectedCard(null)}>
          <div
            className="max-h-[92vh] w-full max-w-5xl
                       overflow-y-auto rounded-2xl border
                       border-slate-700 bg-[#101927] p-6"
            onClick={(event) => event.stopPropagation()}>
            <div
              className="mb-6 flex items-center
                            justify-between">
              <p
                className="text-xs uppercase tracking-widest
                            text-slate-500">
                Card Intelligence
              </p>

              <button
                onClick={() => setSelectedCard(null)}
                className="rounded-lg p-2 text-slate-400
                           hover:bg-slate-800">
                <X size={22} />
              </button>
            </div>

            {/* CARD INFORMATION */}

            <div className="grid gap-6 md:grid-cols-[230px_1fr]">
              <CardImage card={selectedCard} />

              <div>
                <h2 className="text-3xl font-semibold text-white">
                  {selectedCard.cardmarket_name}
                </h2>

                <p className="mt-2 text-slate-400">
                  {selectedCard.set_name || "Unknown set"}
                </p>

                <div className="mt-5 grid grid-cols-2 gap-4">
                  {[
                    ["Collector Number", selectedCard.collector_number],
                    ["Rarity", selectedCard.rarity],
                    ["EDHREC Rank", selectedCard.edhrec_rank],
                    ["Product ID", selectedCard.idProduct],
                    ["Release Date", selectedCard.released_at],
                    ["Variants", selectedCard.variant_count],
                    ["Finishes", selectedCard.finishes?.join(", ")],
                    ["Reserved List", selectedCard.reserved ? "Yes" : "No"],
                  ].map(([label, value]) => (
                    <div
                      key={label}
                      className="rounded-lg border
                                 border-slate-800 p-3">
                      <p className="text-xs text-slate-500">{label}</p>

                      <p className="mt-1 text-sm capitalize">{value ?? "—"}</p>
                    </div>
                  ))}
                </div>

                <div className="mt-5 flex flex-wrap gap-3">
                  <a
                    href={`https://www.cardmarket.com/en/Magic/Products/Search?searchString=${encodeURIComponent(
                      selectedCard.cardmarket_name,
                    )}`}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-2 rounded-lg
                               border border-slate-700
                               px-4 py-2 text-sm">
                    Search Cardmarket
                    <ExternalLink size={14} />
                  </a>
                </div>
              </div>
            </div>

            {/* PRICE SUMMARY */}

            <div className="my-7 grid grid-cols-2 gap-4">
              <div
                className="rounded-xl border
                              border-slate-800 bg-[#090e17] p-5">
                <p className="text-sm text-slate-400">Price Trend</p>

                <p
                  className="mt-2 text-3xl font-semibold
                              text-emerald-400">
                  {money(selectedCard.prices?.trend)}
                </p>
              </div>

              <div
                className="rounded-xl border
                              border-slate-800 bg-[#090e17] p-5">
                <p className="text-sm text-slate-400">Foil Price Trend</p>

                <p
                  className="mt-2 text-3xl font-semibold
                              text-purple-400">
                  {money(selectedCard.prices?.["trend-foil"])}
                </p>
              </div>
            </div>

            {/* PRICE HISTORY */}

            <div
              className="mb-7 rounded-xl border
                            border-slate-800 bg-[#090e17] p-5">
              <div
                className="mb-5 flex flex-wrap
                              items-center justify-between gap-3">
                <h3
                  className="flex items-center gap-2
                               font-semibold">
                  <TrendingUp size={18} className="text-emerald-400" />
                  Price History
                </h3>

                <div className="flex gap-1">
                  {[7, 14, 30, 60, 90].map((days) => (
                    <button
                      key={days}
                      onClick={() => setHistoryDays(days)}
                      className={`rounded px-3 py-2 text-xs ${
                        historyDays === days
                          ? "bg-emerald-500/15 text-emerald-400"
                          : "text-slate-500"
                      }`}>
                      {days}D
                    </button>
                  ))}
                </div>
              </div>

              {history.length < 2 ? (
                <div
                  className="flex h-48 flex-col
                                items-center justify-center
                                text-slate-500">
                  <Activity size={30} />

                  <p className="mt-3 text-sm">
                    Not enough historical data yet.
                  </p>

                  <p className="mt-1 text-xs">
                    Daily snapshots will populate this chart.
                  </p>
                </div>
              ) : (
                <div className="h-[280px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={history}>
                      <defs>
                        <linearGradient
                          id="priceGradient"
                          x1="0"
                          y1="0"
                          x2="0"
                          y2="1">
                          <stop
                            offset="0%"
                            stopColor="#10b981"
                            stopOpacity={0.3}
                          />

                          <stop
                            offset="100%"
                            stopColor="#10b981"
                            stopOpacity={0}
                          />
                        </linearGradient>
                      </defs>

                      <CartesianGrid stroke="#1e293b" vertical={false} />

                      <XAxis
                        dataKey="date"
                        stroke="#64748b"
                        tick={{ fontSize: 10 }}
                      />

                      <YAxis stroke="#64748b" tick={{ fontSize: 10 }} />

                      <Tooltip
                        contentStyle={{
                          background: "#101927",
                          border: "1px solid #334155",
                          borderRadius: "10px",
                          color: "#e2e8f0",
                        }}
                      />

                      <Area
                        type="monotone"
                        dataKey="trend"
                        name="Price Trend"
                        stroke="#10b981"
                        strokeWidth={2}
                        fill="url(#priceGradient)"
                        connectNulls={false}
                      />

                      <Area
                        type="monotone"
                        dataKey="trend_foil"
                        name="Foil Trend"
                        stroke="#a78bfa"
                        strokeWidth={2}
                        fill="transparent"
                        connectNulls={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* ALL 12 CARDMARKET PRICES */}

            <div
              className="overflow-hidden rounded-xl
                            border border-slate-800">
              <table className="w-full text-sm">
                <thead className="bg-[#090e17]">
                  <tr>
                    <th className="p-4 text-left text-slate-400">
                      Price Metric
                    </th>
                    <th className="p-4 text-right text-emerald-400">Normal</th>
                    <th className="p-4 text-right text-purple-400">Foil</th>
                  </tr>
                </thead>

                <tbody>
                  {priceMetrics.map(([label, key]) => (
                    <tr key={key} className="border-t border-slate-800">
                      <td className="p-4 text-slate-400">{label}</td>

                      <td className="p-4 text-right">
                        {money(selectedCard.prices?.[key])}
                      </td>

                      <td className="p-4 text-right">
                        {money(selectedCard.prices?.[`${key}-foil`])}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
