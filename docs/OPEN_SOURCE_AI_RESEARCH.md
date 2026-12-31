# Open-source visual-search research

This project uses research from public repositories as architectural references. No source files were copied into Attic Radar as part of this change.

## Reviewed projects

- [FashionCLIP](https://github.com/patrickjohncyh/fashion-clip) — fashion-domain image/text embeddings. The repository identifies its code as MIT-licensed. Attic Radar already uses a fashion-focused SigLIP encoder with a CLIP fallback, so adding another large model would duplicate work and increase model-download/runtime costs. The model weights and any downstream assets should be checked under their own terms before redistribution.
- [Glance: Multimodal Fashion & Context Retrieval](https://github.com/cneuralnetwork/glance-multimodal-fashion-retrieval) — useful design ideas: whole-image plus localized evidence, explicit attribute-to-item matching, multi-signal reranking, and explainable score components. Its README describes a comparatively heavyweight pipeline with garment annotations, optional LoRA training, vector database infrastructure, and local VLM/GPU requirements. We adapt the *design ideas* rather than importing its code; no compatible license was verified during review.
- [Fashion Visual Search](https://github.com/TanyaChan516/fashion-visual-search) — SigLIP2 retrieval, zero-shot metadata, and metadata-aware reranking. Its described stack includes FAISS and optional garment detection/segmentation. We did not add its model stack or assets.
- [imagededup](https://github.com/idealo/imagededup) — Apache-2.0 image deduplication library covering perceptual hashes and CNN-based near-duplicate detection. It is a useful reference for a later *duplicate warning* feature. It is not installed here, and duplicate-looking photos must never automatically merge separate seller listings.
- [Deep Fashion Retrieval](https://github.com/ihciah/deep-fashion-retrieval) and [Image-Text Multimodal Fashion Retrieval](https://github.com/Pyligent/Fashion-Image-Text-Multimodal-retrieval) — older research/course implementations. They require separate datasets and/or training and did not provide a clear license in the repository metadata reviewed, so their code was not reused.

## Changes inspired by the review

- Keep the existing configured FashionSigLIP model and CLIP fallback. Do not require a paid endpoint, API key, external hosted inference service, or new model weights.
- Extend the existing zero-shot visual tagger to infer conservative silhouette and style attributes from listing photos and Pinterest reference photos.
- Feed those tags into the existing attribute-evidence ranker, which already checks silhouette/style conflicts and matches.
- Invalidate cached Pinterest scores so the expanded attribute vocabulary is actually evaluated on the next matching run.
- Keep the existing color/edge auxiliary score as a small tie-break signal, not as a replacement for the main vision model.

## Important limitations

Zero-shot tags are model predictions, not verified facts. They are only supplementary evidence; explicit listing metadata and the primary image model remain important. No claim is made that this change trains model weights from visitor feedback. Shared feedback currently changes ranking signals; it is not backpropagation or model fine-tuning.

## Future candidates

A safe next experiment is localized crop scoring using the already-installed encoder, measured against a small manually reviewed set of Attic Radar examples. It should be feature-flagged and benchmarked before it can affect production ranking. A later duplicate-photo detector should flag likely duplicates for review while preserving distinct listing IDs.
