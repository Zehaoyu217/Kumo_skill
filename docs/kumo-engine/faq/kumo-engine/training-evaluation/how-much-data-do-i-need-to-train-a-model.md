> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# How much data do I need to train a model?

> Plan training data coverage separately from compute capacity

There is no universal minimum table count, entity count, or history window for good predictive performance. Start with relevant tables and enough labeled examples to evaluate the task on held-out data.

For temporal tasks, allow history for input features and subsequent observations for labels in each training, validation, and test period. Add data based on gaps in coverage and validation results.

See [Generate a Training Table](/sdgm/kumo-engine/user-code-guide/train-a-model/training-tables#generate-a-training-table) for training windows and splits. The [GPU Sizing guide](/sdgm/kumo-engine/get-started-with-kumo-engine/gpu-sizing) covers hardware requirements, not minimum sample counts.