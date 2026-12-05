import type { ReactNode } from 'react'
import { Logo } from '@/components/layout/Logo'
import { LoginHero } from './LoginHero'

/** Login and first-login password screens: brand panel with the fabric roll picture + a form card. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <section className="relative flex flex-col overflow-hidden bg-ink text-linen">
        <div
          className="pointer-events-none absolute inset-0 opacity-60"
          style={{
            backgroundImage:
              'radial-gradient(circle at 30% 20%, rgb(200 150 62 / 0.22), transparent 55%), radial-gradient(circle at 80% 90%, rgb(142 42 59 / 0.25), transparent 50%)',
          }}
          aria-hidden
        />
        <div className="relative z-10 flex items-center justify-between p-5 lg:p-8">
          <Logo />
        </div>
        <div className="relative z-10 mx-auto h-56 w-full max-w-xl sm:h-72 lg:h-auto lg:flex-1">
          <LoginHero />
        </div>
        <div className="relative z-10 hidden p-8 lg:block">
          <p className="max-w-md text-3xl leading-tight font-extrabold">
            Every item, every sale, <span className="text-thread">every rupee</span> — in one place.
          </p>
          <div className="tape-divider mt-5 max-w-md" />
          <p className="mt-4 max-w-md text-linen/70">
            Billing, stock, udhaar and reports made for your business.
          </p>
        </div>
      </section>

      <section className="flex items-start justify-center px-5 py-8 sm:items-center lg:px-12">
        {children}
      </section>
    </div>
  )
}

export const authCardClass =
  'w-full max-w-sm animate-rise-in rounded-3xl border border-line bg-surface p-6 shadow-(--shadow-card) sm:p-8'
