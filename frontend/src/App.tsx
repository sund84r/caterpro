import { lazy, Suspense, useEffect } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { LogOut, UtensilsCrossed } from "lucide-react";
import { api } from "./api";
import { AssistantButton } from "./AssistantButton";
import { clearSession, readSession, useSession } from "./session";
import { LoadingScreen } from "./LoadingScreen";
import { ThemeToggle } from "./theme";

const HomePage = lazy(() => import("./pages/HomePage"));
const CatalogPage = lazy(() => import("./pages/CatalogPage"));
const BookPage = lazy(() => import("./pages/BookPage"));
const BookingsPage = lazy(() => import("./pages/BookingsPage"));
const LoginPage = lazy(() => import("./pages/LoginPage"));
const StaffPage = lazy(() => import("./pages/StaffPage"));
const CatalogAdminPage = lazy(() => import("./pages/CatalogAdminPage"));

function navClass(active: boolean) {
  return active ? "font-semibold text-burgundy" : "text-ink/80 hover:text-ink";
}

export default function App() {
  const session = useSession();
  const navigate = useNavigate();
  useEffect(() => {
    const token = readSession()?.token;
    if (!token) return;
    api("/api/auth/me").catch(() => {
      /* api() clears a rejected session */
    });
  }, [session?.token]);

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-line bg-card/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-5 gap-y-3 px-4 py-3">
          <Link to={session && session.role !== "customer" ? "/staff" : "/"} className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-burgundy text-white">
              <UtensilsCrossed className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="font-display text-lg font-semibold leading-none tracking-tight">CaterPro</span>
          </Link>
          <nav className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <NavLink to="/catalog" className={({ isActive }) => navClass(isActive)}>
              Menu
            </NavLink>
            {(!session || session.role === "customer") && (
              <>
                <NavLink to="/book" className={({ isActive }) => navClass(isActive)}>
                  Book
                </NavLink>
                <NavLink to="/bookings" className={({ isActive }) => navClass(isActive)}>
                  Bookings
                </NavLink>
              </>
            )}
            {session && session.role !== "customer" && (
              <>
                <NavLink to="/staff" className={({ isActive }) => navClass(isActive)} end>
                  Kitchen
                </NavLink>
                <NavLink to="/staff/catalog" className={({ isActive }) => navClass(isActive)}>
                  Dishes
                </NavLink>
              </>
            )}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
            {session ? (
              <>
                <span className="hidden text-sm sm:inline">{session.name}</span>
                <button
                  type="button"
                  className="btn-ghost px-3 py-2"
                  onClick={() => {
                    void (async () => {
                      try {
                        await api("/api/auth/logout", { method: "POST" });
                      } catch {
                        /* The browser session is cleared either way. */
                      }
                      clearSession();
                      navigate("/login");
                    })();
                  }}
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  Sign out
                </button>
              </>
            ) : (
              <Link to="/login" className="btn px-4 py-2">
                Sign in
              </Link>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Suspense fallback={<LoadingScreen />}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/catalog" element={<CatalogPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/book"
            element={
              <RequireCustomer>
                <BookPage />
              </RequireCustomer>
            }
          />
          <Route
            path="/bookings"
            element={
              <RequireCustomer>
                <BookingsPage />
              </RequireCustomer>
            }
          />
          <Route
            path="/staff"
            element={
              <RequireStaff>
                <StaffPage />
              </RequireStaff>
            }
          />
          <Route
            path="/staff/catalog"
            element={
              <RequireStaff>
                <CatalogAdminPage />
              </RequireStaff>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        </Suspense>
      </main>
      <AssistantButton />
    </div>
  );
}

function RequireCustomer({ children }: { children: JSX.Element }) {
  const session = useSession();
  const location = useLocation();
  if (!session) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.hash)}`} replace />;
  if (session.role !== "customer") {
    return (
      <section className="ticket mx-auto max-w-lg p-6">
        <h1 className="font-display text-3xl">Customer sign-in needed</h1>
        <p className="mt-2 text-sm leading-6">Event booking uses a customer account. Kitchen sign-in stays on the dashboard.</p>
        <Link to="/staff" className="btn mt-5">
          Open the kitchen
        </Link>
      </section>
    );
  }
  return children;
}

function RequireStaff({ children }: { children: JSX.Element }) {
  const session = useSession();
  const location = useLocation();
  if (!session) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname)}`} replace />;
  if (session.role === "customer") return <Navigate to="/" replace />;
  return children;
}
