import { Link, NavLink, Outlet } from "react-router-dom";

export function Layout() {
  const navClass = ({ isActive }: { isActive: boolean }) =>
    `px-3 py-2 rounded-md text-sm font-medium transition-colors ${
      isActive
        ? "bg-blue-700 text-white"
        : "text-gray-300 hover:bg-gray-700 hover:text-white"
    }`;

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <nav className="bg-gray-900 border-b border-gray-800">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-14 items-center justify-between">
            <Link to="/" className="flex items-center gap-2">
              <span className="text-lg font-bold text-white">Econ Alignment</span>
              <span className="hidden sm:inline text-xs text-gray-400">Congress Scorecard</span>
            </Link>
            <div className="flex gap-1">
              <NavLink to="/" end className={navClass}>
                Map
              </NavLink>
              <NavLink to="/rankings" className={navClass}>
                Rankings
              </NavLink>
              <NavLink to="/about" className={navClass}>
                About
              </NavLink>
            </div>
          </div>
        </div>
      </nav>
      <main className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-6">
        <Outlet />
      </main>
    </div>
  );
}
