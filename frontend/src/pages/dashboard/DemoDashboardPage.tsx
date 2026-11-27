import React from 'react';
import { LiveDashboardPage } from './LiveDashboardPage';

/**
 * DemoDashboardPage now renders the live production dashboard directly.
 * All demo/mock data has been eliminated so that all visitor and user portals
 * fetch real, live cloud account resources and telemetry.
 */
export const DemoDashboardPage: React.FC = () => {
  return <LiveDashboardPage />;
};
