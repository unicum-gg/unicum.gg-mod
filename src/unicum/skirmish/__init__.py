"""The detachment member list's own sort, kept across its refreshes.

One product of unicum.gg (tools/products.py). The client's list rebuilds
itself as members come and go and loses the order it was in; this adds the
two rating orders and remembers the choice in
mods/configs/unicum/room_sort.json, whose name stays as it is so a player
does not lose the order they picked.
"""
