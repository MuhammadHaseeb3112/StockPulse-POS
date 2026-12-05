import { lazy, Suspense, useEffect, type ReactNode } from 'react'
import { createBrowserRouter, Navigate, Outlet, RouterProvider, useLocation, useNavigate } from 'react-router'
import { NAV_ITEMS } from '@/components/layout/nav'
import { Spinner } from '@/components/ui/Spinner'
import { useCurrentUser } from '@/features/auth/useMe'
import { onAuthLost } from '@/lib/api'
import { session } from '@/lib/session'
import { roleAtLeast, type Role } from '@/lib/types'

const LoginPage = lazy(() => import('@/features/auth/pages/LoginPage'))
// The app shell (menus, dialogs) is a separate chunk too, so the login page stays small on phones.
const AppShell = lazy(() => import('@/components/layout/AppShell').then((m) => ({ default: m.AppShell })))
const SettingsLayout = lazy(() =>
  import('@/features/settings/components/SettingsLayout').then((m) => ({ default: m.SettingsLayout })),
)
const FirstPasswordPage = lazy(() =>
  import('@/features/auth/pages/ChangePasswordPage').then((m) => ({ default: m.FirstPasswordPage })),
)
const ChangePasswordPage = lazy(() => import('@/features/auth/pages/ChangePasswordPage'))
const DashboardPage = lazy(() => import('@/features/dashboard/pages/DashboardPage'))
const ComingSoonPage = lazy(() => import('@/features/placeholder/pages/ComingSoonPage'))
const UiKitPage = lazy(() => import('@/features/ui-kit/pages/UiKitPage'))
const StoreSettingsPage = lazy(() => import('@/features/settings/pages/StoreSettingsPage'))
const BranchesPage = lazy(() => import('@/features/settings/pages/BranchesPage'))
const PaymentAccountsPage = lazy(() => import('@/features/settings/pages/PaymentAccountsPage'))
const StaffPage = lazy(() => import('@/features/settings/pages/StaffPage'))
const ProductsPage = lazy(() => import('@/features/catalog/pages/ProductsPage'))
const ProductNewPage = lazy(() => import('@/features/catalog/pages/ProductNewPage'))
const ProductEditPage = lazy(() => import('@/features/catalog/pages/ProductEditPage'))
const CatalogSetupPage = lazy(() => import('@/features/catalog/pages/CatalogSetupPage'))
const StockPage = lazy(() => import('@/features/stock/pages/StockPage'))
const LabelsPage = lazy(() => import('@/features/labels/pages/LabelsPage'))
const PosPage = lazy(() => import('@/features/sales/pages/PosPage'))
const SalesPage = lazy(() => import('@/features/sales/pages/SalesPage'))
const SalePage = lazy(() => import('@/features/sales/pages/SalePage'))
const CustomersPage = lazy(() => import('@/features/customers/pages/CustomersPage'))
const CustomerPage = lazy(() => import('@/features/customers/pages/CustomerPage'))
const ReturnsPage = lazy(() => import('@/features/returns/pages/ReturnsPage'))
const PromotionsPage = lazy(() => import('@/features/promotions/pages/PromotionsPage'))
const ReportsPage = lazy(() => import('@/features/reports/pages/ReportsPage'))

function PageLoader() {
  return (
    <div className="grid min-h-[40vh] place-items-center">
      <Spinner />
    </div>
  )
}

/** Sends the user to login whenever the session cannot be refreshed. */
function Root() {
  const navigate = useNavigate()
  useEffect(() => {
    onAuthLost(() => navigate('/login', { replace: true, state: { expired: true } }))
    return () => onAuthLost(null)
  }, [navigate])
  return (
    <Suspense fallback={<PageLoader />}>
      <Outlet />
    </Suspense>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const location = useLocation()
  if (!session.isLoggedIn()) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return children
}

/** Screens for a minimum role (the API checks again on every request). */
function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const me = useCurrentUser()
  if (!roleAtLeast(me.role, role)) return <Navigate to="/" replace />
  return children
}

const placeholderRoutes = NAV_ITEMS.filter(
  (item) =>
    ![
      '/',
      '/settings',
      '/products',
      '/stock',
      '/pos',
      '/sales',
      '/customers',
      '/returns',
      '/promotions',
      '/reports',
    ].includes(item.to) && !item.devOnly,
).map((item) => ({
  path: item.to.slice(1),
  element: (
    <RequireRole role={item.minRole}>
      <ComingSoonPage title={item.label} phase={item.phase} />
    </RequireRole>
  ),
}))

const router = createBrowserRouter([
  {
    element: <Root />,
    children: [
      { path: '/login', element: <LoginPage /> },
      {
        path: '/change-password',
        element: (
          <RequireAuth>
            <FirstPasswordPage />
          </RequireAuth>
        ),
      },
      {
        path: '/',
        element: (
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        ),
        children: [
          { index: true, element: <DashboardPage /> },
          { path: 'account/password', element: <ChangePasswordPage /> },
          {
            path: 'settings',
            element: (
              <RequireRole role="manager">
                <SettingsLayout />
              </RequireRole>
            ),
            children: [
              { index: true, element: <Navigate to="store" replace /> },
              { path: 'store', element: <StoreSettingsPage /> },
              { path: 'branches', element: <BranchesPage /> },
              { path: 'payment-accounts', element: <PaymentAccountsPage /> },
              { path: 'staff', element: <StaffPage /> },
            ],
          },
          {
            path: 'products',
            element: (
              <RequireRole role="manager">
                <Outlet />
              </RequireRole>
            ),
            children: [
              { index: true, element: <ProductsPage /> },
              { path: 'new', element: <ProductNewPage /> },
              { path: 'setup', element: <CatalogSetupPage /> },
              { path: 'labels', element: <LabelsPage /> },
              { path: ':id', element: <ProductEditPage /> },
            ],
          },
          { path: 'pos', element: <PosPage /> },
          { path: 'sales', element: <SalesPage /> },
          { path: 'sales/:id', element: <SalePage /> },
          { path: 'customers', element: <CustomersPage /> },
          { path: 'customers/:id', element: <CustomerPage /> },
          { path: 'returns', element: <ReturnsPage /> },
          {
            path: 'reports',
            element: (
              <RequireRole role="manager">
                <ReportsPage />
              </RequireRole>
            ),
          },
          {
            path: 'promotions',
            element: (
              <RequireRole role="manager">
                <PromotionsPage />
              </RequireRole>
            ),
          },
          {
            path: 'stock',
            element: (
              <RequireRole role="manager">
                <StockPage />
              </RequireRole>
            ),
          },
          ...placeholderRoutes,
          ...(import.meta.env.DEV ? [{ path: 'ui-kit', element: <UiKitPage /> }] : []),
          { path: '*', element: <Navigate to="/" replace /> },
        ],
      },
    ],
  },
])

export default function App() {
  return <RouterProvider router={router} />
}
