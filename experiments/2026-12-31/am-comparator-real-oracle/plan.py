"""Fixed from the source of the 16 known MREs and the two V controls.
Each row names the caller's first line, invocation line, selector, and
all possible source-body declaration lines in the closed fixture.
A zero-length body list includes external and abstract-only sites.
"""
SITES = {
    'array_of_a_call_assigned': [(6, 6, 'data', [5])],
    'caps_class_name': [(4, 4, 'find', [7])],
    'chained_generic_result': [(4, 4, 'multiply', [11]), (4, 4, 'add', [10])],
    'dollar_name_import': [(6, 6, 'check', [3])],
    'generic_override': [(4, 4, 'add', [10])],
    'guessed_jdk_type': [(6, 7, 'seek', []), (6, 8, 'close', []), (6, 9, 'read', [])],
    'jdk_hierarchy': [(7, 7, 'close', [12]), (11, 11, '<init>', [])],
    'library_field': [(7, 7, '<init>', []), (8, 8, 'available', [8, 10, 11, 12, 13, 14, 15])],
    'list_remove_type': [(6, 6, 'append', [11]), (6, 6, 'remove', [])],
    'private_of_parent': [(8, 8, 'push', [9]), (8, 8, 'next', [])],
    'private_virtual': [(5, 5, 'factory', [4])],
    'short_constant': [(6, 6, '<init>', []), (7, 7, 'select', [8])],
    'static_import_field': [],
    'super_with_interface': [(9, 9, 'clone', [])],
    'two_dimensional_array': [(4, 4, 'fill', [5])],
    'type_variable_bound': [(11, 11, 'check', [8]), (11, 11, 'size', [])],
}
CONTROLS = {
    'plain': [(11, 12, 'touch', [8]), (11, 13, 'storage', [9])],
    'with_abstract': [(11, 12, 'touch', [8]), (11, 13, 'storage', [9]), (11, 14, 'signal', [])],
}
# No fitting to producer outputs. Main outcome = sign of own_hits - joern_hits
# for each CLI, micro over caller/body pairs. Report both counts, not a tie
# if outcome is undefined. Retain the self-edge and all seven dynamic targets.
# Direct body and site/body predictions are scored over the full local cohort.
# Compare also after excluding the entire seven-target case, without reweighting.
