"""What the client only gives once, and every product draws on.

The core of unicum.gg (tools/products.py): the session that owns every hook,
the settings window and its file on disk, the account link, the uploads, the
two Scaleform views and the Gameface layouts that are the shared canvas, the
site's API client, and the badges and flags a product draws WITH.

Using it is the condition of using any product, so it has no page of its own:
it rides in every product's zip. `unicum/__init__.py` brings it up once, on
first use, whichever product asks first, and `unicum.API` is what a product
checks when the core it got is not the one it shipped with.

Nothing here imports a product. The one exception is the enumeration in
`unicum/__init__.py`, which is the seam the split turns on and is declared as
such in `tools/products.py`.
"""
