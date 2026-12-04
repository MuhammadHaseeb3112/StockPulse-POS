/** Simple, honest strength hint (the server does the real check). */
export function passwordProblems(password: string): string[] {
  const problems: string[] = []
  if (password.length < 8) problems.push('At least 8 characters')
  if (/^\d+$/.test(password)) problems.push('Not only numbers')
  if (password && !/[a-zA-Z]/.test(password)) problems.push('Add some letters')
  return problems
}
