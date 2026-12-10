# Catalog photos

For every catalog photo showing the entire product, including additional gallery views, use a square frame. Center the entire product and keep its original proportions. The larger dimension of the product should occupy about 90% of the frame, leaving about 5% on each side along that axis. Check the result visually before publishing.

Use separate, verified photos of the exact model for additional gallery views. Keep the original framing of intentional detail shots and avoid making additional gallery images by cropping the main photo.

# Catalog maintenance traffic

Mark every live MNE2 product-page request made to edit, preview, or verify the catalog. For HTTP tools and browser contexts append `MNE2-Catalog-QA/1.0` to the User-Agent for requests to MNE2. If a tool cannot set the User-Agent, open each product URL with the query parameter `mne2_qa=1`, preserving existing parameters. Use local previews or FTPS when neither marker can be applied. Keep customer-facing links, published HTML, and shared URLs free of this parameter.
