/** Props passed to each mocked chart, in render order. */
export const chartCalls: { name: string; props: Record<string, any> }[] = [];

export const chartsOf = (name: string) =>
  chartCalls.filter((c) => c.name === name).map((c) => c.props);

/** A stand-in for an MUI X chart. The real chart needs a measured layout to draw. */
export const fakeChart = (name: string) => {
  const FakeChart = (props: Record<string, any>) => {
    chartCalls.push({ name, props });
    return <div data-testid={name} />;
  };
  return FakeChart;
};
