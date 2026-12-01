# Recovering gRPC Java providers from Joern

The saved FLOW lists a service registration as an unresolved addService call. Point the ranker at the raw CPGs from the same export to inspect its receiver and argument. Graphviz gvpr is required only when this option finds a Java registration to inspect.

```sh
python3 -m eval.rca_artifact_rank BUILD/flow incident.json --cpg-root BUILD/services --require-fsm
```

The optional reader follows the physical call up its AST through the saved FLOW anchor to the named method. It requires a gRPC ServerBuilder receiver and a first argument whose concrete type resolves to a local TYPE_DECL. That declaration must name a generated matching FooGrpc.FooImplBase superclass in the generic signature or inheritance field. The contract is inferred from this superclass. Unsupported receivers, shared owners and unproved type bindings contribute no edge. Class and service directory names can be unrelated.

In the saved AdService CPG the addService CALL is 30064771086. Its RECEIVER 30064771087 is io.grpc.ServerBuilder.forPort. Its first ARGUMENT 25769803777 has TYPE_FULL_NAME hipstershop.AdService$AdServiceImpl. TYPE_DECL 167503724545 identifies the generated base through GENERIC_SIGNATURE. In this CPG the inheritance field alone contains an imprecise package. The original source independently shows the registration on line 59 and the superclass on line 84. [Pinned Java source](https://github.com/GoogleCloudPlatform/microservices-demo/blob/c7cb6d5bfd6ea3aed768634ebbcb98cb7a523712/src/adservice/src/main/java/hipstershop/AdService.java#L59-L84)

On 30 RE3-OB cases at the original boundary, adding the evidence to the same ranker changes unique first-place hits from 22 to 25, guaranteed top three remains 30, and pessimistic MRR changes from 0.85 to 0.90. All three recovered first-place hits are in adservice. We selected this language case retrospectively after examining the previous misses; these three cases do not constitute an independent test. CI runs the same rule and the same log windows on RE2-OB and reports absent or dominated targets for the four channels. No label or service name enters the resolver.

The Java check establishes a source-level registration and a possible client edge. Whether this software version was deployed and that specific call carried an incident request remain separate questions.

## Identical scoring on RE2 and RE3

Unique first place, guaranteed top three/five and mean reciprocal pessimistic rank at the annotated injection time:

| Cases | Evidence | AC@1 | AC@3 | Recall@5 | MRR |
| --- | --- | ---: | ---: | ---: | ---: |
| 30 RE3-OB | Logs | 18/30 | 27/30 | 29/30 | .75556 |
| 30 RE3-OB | Logs + registered FLOW | 22/30 | 30/30 | 30/30 | .85000 |
| 30 RE3-OB | Logs + registered FLOW + Java CPG | 25/30 | 30/30 | 30/30 | .90000 |
| 90 RE2-OB | Logs | 12/90 | 32/90 | 45/90 | .30978 |
| 90 RE2-OB | Logs + registered FLOW | 14/90 | 34/90 | 46/90 | .33164 |
| 90 RE2-OB | Logs + registered FLOW + Java CPG | 14/90 | 34/90 | 46/90 | .32793 |

On RE2 the Java extension keeps AC@1/3/5 unchanged at all three tested offsets and reduces MRR by .00370. At the original boundary, 17 labeled services receive no positive vote and in another 52 cases a competitor equals or beats the target on every channel. Consequently at most 21 of 90 targets can rank uniquely first by reweighting these four votes with nonnegative weights. This bound is necessary and may be unattainable. RE3 has three dominated targets and a corresponding bound of 27 out of 30.

## Which runtime pairs still lack a static edge?

In 30 RE3-OB traces, all three missing pairs have a parent and child in the same trace; each count covers the ten-minute window around injection. The Java addition is a separate, source-confirmed edge from frontend to adservice. We found **zero** linked spans for that direction in these windows. The evidence for its ranking effect comes from the source and incident logs.

| Observed direction | Linked spans | Where the type evidence stopped |
| --- | ---: | --- |
| checkoutservice → paymentservice | 3,229 | Go FLOW contains PaymentServiceClient.Charge in anchor 30064773549, line 370. The provider has one saved FLOW with no registration. Raw Node CPG CALL 30064771385, line 88, does call addService with PaymentService.service, but its callee type is inferred only as a local server member. |
| frontend → recommendationservice | 65,545 | The consumer's typed client call is in FLOW anchor 30064774879, line 100. Raw Python CALL 30064772447, line 143, is add_RecommendationServiceServicer_to_server. That startup registration is absent from the provider's 28 saved entrypoint FLOWs. |
| recommendationservice → productcatalogservice | 65,545 | The provider is already registered. At line 73 the consumer's Joern CALL 30064772297 has METHOD_FULL_NAME ending in ListProducts.__init__; the intact client method survives only in DYNAMIC_TYPE_HINT_FULL_NAME. The saved semantic unit 30064772298 does not preserve that hint. |

The extended graph has nine directed edges. Of those, six were corroborated by the nine observed cross-service directions. The three uncorroborated static directions are frontend → adservice and the two edges to shippingservice. An unobserved direction can still execute in another trace.
