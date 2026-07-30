"""Dependency resolution for indicator calculations."""

from __future__ import annotations

import networkx as nx

from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorDefinition


class DependencyEngine:
    def resolve_order(self, indicators: list[IndicatorDefinition]) -> list[IndicatorDefinition]:
        graph = nx.DiGraph()
        lookup = {indicator.id: indicator for indicator in indicators}

        for indicator in indicators:
            graph.add_node(indicator.id)
            for dependency in indicator.depends_on:
                if dependency in lookup:
                    graph.add_edge(dependency, indicator.id)

        if not nx.is_directed_acyclic_graph(graph):
            msg = "Indicator dependency graph contains a cycle."
            raise ValueError(msg)

        return [lookup[indicator_id] for indicator_id in nx.topological_sort(graph)]
