export function subscriptionPlanName(plan: { name: string; period?: string }): string {
  return (plan.period === 'yearly' && !plan.name.startsWith('اشتراک از الان تا تاریخ')) || plan.name === 'اشتراک سالانه'
    ? 'اشتراک از الان تا پایان سال تحصیلی'
    : plan.name
}
