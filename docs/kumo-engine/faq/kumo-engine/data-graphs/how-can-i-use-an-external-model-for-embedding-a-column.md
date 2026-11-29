> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Can I use an external model to embed a column?

> Use precomputed vectors as Kumo Engine features

Yes. Compute the embeddings before ingestion and store one fixed-length vector of floating-point values per row. Assign the column `stype="sequence"` and use the `NumericalList` encoder.

Use the same embedding model and preprocessing during training and prediction. See [Sequence and Embedding Encoder](/sdgm/kumo-engine/user-code-guide/set-up-a-graph/encoder-selection#sequence-and-embedding-encoder) for configuration.

To generate entity vectors from a trained Kumo model, see [Embedding Outputs](/sdgm/faq/kumo-engine/predictions-outputs/embedding-outputs).