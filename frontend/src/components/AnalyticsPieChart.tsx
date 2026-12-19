import React from "react";
import { Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

export type AnalyticsPieDatum = {
  name: string;
  value: number;
  fill: string;
};

type AnalyticsPieChartProps = {
  data: AnalyticsPieDatum[];
  label: string;
  detail: string;
  formatValue?: (value: number) => string;
};

export const AnalyticsPieChart: React.FC<AnalyticsPieChartProps> = ({
  data,
  label,
  detail,
  formatValue = (value) => value.toLocaleString(),
}) => {
  const total = data.reduce((sum, entry) => sum + entry.value, 0);

  const renderTooltip = ({ active, payload }: any) => {
    const item = payload?.[0]?.payload as AnalyticsPieDatum | undefined;
    if (!active || !item) return null;

    const share = total ? (item.value / total) * 100 : 0;

    return (
      <div className="rounded-lg border border-border-color bg-bg-card px-3 py-2 text-xs text-text-main shadow-md">
        <div className="font-semibold">{item.name}</div>
        <div>
          {formatValue(item.value)}{" "}
          <span className="text-text-inverse">({share.toFixed(1)}%)</span>
        </div>
      </div>
    );
  };

  if (!data.length) {
    return (
      <div className="analytics-pie-chart flex min-h-56 items-center justify-center text-xs text-text-muted">
        No records to display
      </div>
    );
  }

  return (
    <div className="bg-bg-card rounded-md p-4 flex flex-col gap-2">
      <div className="">
        <p className="kpi-label">{label}</p>
        <span className="kpi-detail">{detail}</span>
      </div>
      <div className="analytics-pie-chart flex flex-col gap-2 h-full">
        <div className="grid grid-cols-2 gap-x-4 gap-y-2 w-full">
          {data.map((item) => {

            return (
              <div
                key={item.name}
                className="flex w-full min-w-0 items-start justify-between gap-3 rounded-md"
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: item.fill }}
                    aria-hidden="true"
                  />
                  <span className="truncate kpi-detail">{item.name}</span>
                </span>
                <span className="shrink-0 text-right font-semibold text-text-main kpi-detail">
                  {formatValue(item.value)}
                </span>
              </div>
            );
          })}
        </div>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              cx="50%"
              cy="50%"
              innerRadius={46}
              outerRadius={72}
              paddingAngle={3}
              cornerRadius={6}
              nameKey="name"
              dataKey="value"
              strokeWidth={0}
            />
            <Tooltip content={renderTooltip} />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
