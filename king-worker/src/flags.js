// Feature flag silver_economy. Default OFF: every route answers 404 until the owner turns it on.
export function silverEconomyEnabled(env) {
  return !!env && (env.SILVER_ECONOMY === '1' || env.SILVER_ECONOMY === 'true');
}
