# Recovering gRPC Java providers from Joern

The saved FLOW lists a service registration as an unresolved addService call. Point the ranker at the raw CPGs from the same export to inspect its receiver and argument. Graphviz gvpr is required only when this option finds a Java registration to inspect.

```sh
python3 -m eval.rca_artifact_rank BUILD/flow incident.json --cpg-root BUILD/services --require-fsm
```

The optional reader follows the physical call up its AST through the saved FLOW anchor to the named method. It requires a gRPC ServerBuilder receiver and a first argument whose concrete type resolves to a local TYPE_DECL. That declaration must name a generated matching FooGrpc.FooImplBase superclass in the generic signature or inheritance field. The contract is inferred from this superclass. Unsupported receivers, shared owners and unproved type bindings contribute no edge. Class and service directory names can be unrelated.

In the saved AdService CPG the addService CALL is 30064771086. Its RECEIVER 30064771087 is io.grpc.ServerBuilder.forPort. Its first ARGUMENT 25769803777 has TYPE_FULL_NAME hipstershop.AdService$AdServiceImpl. TYPE_DECL 167503724545 identifies the generated base through GENERIC_SIGNATURE. In this CPG the inheritance field alone contains an imprecise package. The original source independently shows the registration on line 59 and the superclass on line 84. [Pinned Java source](https://github.com/GoogleCloudPlatform/microservices-demo/blob/c7cb6d5bfd6ea3aed768634ebbcb98cb7a523712/src/adservice/src/main/java/hipstershop/AdService.java#L59-L84)

On 30 RE3-OB cases at the original boundary, adding the evidence to the same ranker changes unique first-place hits from 22 to 25, guaranteed top three remains 30, and pessimistic MRR changes from 0.85 to 0.90. All three recovered first-place hits are in adservice. We selected this language case retrospectively after examining the previous misses; these three cases do not constitute an independent test. CI runs the same rule and the same log windows on RE2-OB and reports absent or dominated targets for the four channels. No label or service name enters the resolver.

The Java check establishes a source-level registration and a possible client edge. Whether this software version was deployed and that specific call carried an incident request remain separate questions.
