use strict;
use warnings;
use List::Util qw(sum);
my $group=@ARGV ? shift : '';
die if @ARGV || ($group && $group ne '--groups');
my (%reviews,%obs,%summary,%gates,%seen);
sub rows {
    my ($path,$each)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $head=<$h>);
    my @cols=split /,/,$head;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $each->(\%r);
    }
}
sub hit { return $_[0]>0 && $_[0]<=10 ? 1:0 }
for my $file (qw(report-channels eleventh-channels)) {
    rows("results/$file.csv",sub {
        my $r=shift;
        die $r->{issue} if exists $obs{$r->{issue}};
        $obs{$r->{issue}}=$r;
    });
}
rows("results/project-symptoms.csv",sub {
    my $r=shift;
    return unless $r->{primary};
    my $k=$r->{issue};
    die $k if exists $gates{$k};
    for my $c (qw(repo wave logs exceptions frames)) {
        die "$k $c" unless $obs{$k}{$c} eq $r->{$c};
        delete $r->{$c};
    }
    delete @$r{qw(issue primary)};
    die $k unless keys %$r==10;
    $gates{$k}=sum(values %$r)>0 ? 1:0;
});
my @invariant=qw(repo parsed declarations boundMethods nodes edges decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess sourceInvocations siteSource siteOther siteUncertain unvisitedSites gold retrieved target_file declared_targets target_expr pool mapped initialized);
my @variants=qw(values_targets receiver_targets deep_receiver_targets exact_targets bothcall_targets deep_bothcall_targets hard_targets distance combined hard);
my @counts=qw(reports gold retrieved target_expr mapped values receiver unlimited exact bothcall deep_call hard_retained hard_hit lost_by_cut initialized distance combined symptomatic name_trace name_description receiver_cap unlimited_cap trace_cap description_cap);
print join(',',qw(issue wave hypothesis symptom name_trace name_description),@invariant,(map {"prior_$_"} @variants),@variants,'diagnosis'),"\n" unless $group;
my %need=(ninth=>32,tenth=>41,eleventh=>45);
for my $wave (qw(ninth tenth eleventh)) {
    my (%p,%a);
    rows("$wave-reviews.csv",sub {
        my $r=shift;
        die if exists $reviews{$r->{issue}};
        $reviews{$r->{issue}}=$r->{hypothesis};
    });
    for my $run (qw(prior all)) {
        my $dest=$run eq 'prior' ? \%p:\%a;
        rows("whole/results/$wave/$run-audit.csv",sub {
            my $r=shift;
            my $k=$r->{issue};
            return unless $r->{primary};
            die $k if exists $dest->{$k} || !$r->{clean} || !$r->{strict} || $r->{frame_gold};
            $dest->{$k}=$r;
        });
        die $wave unless keys %$dest==$need{$wave};
    }
    for my $k (sort keys %p) {
        my ($p,$a,$o,$kind)=($p{$k},$a{$k},$obs{$k},$reviews{$k});
        die $k if $seen{$k}++ || !$kind || !exists $gates{$k} || !$a || $o->{wave} ne $wave ||
            $o->{gold}!=$a->{gold} || $o->{repo} ne $a->{repo} || !$a->{gold};
        die "$k invariant" if grep {$p->{$_} ne $a->{$_}} @invariant,qw(manifest digest version);
        die "$k mapping" if grep {$a->{$_}!=$a->{gold}} qw(target_file declared_targets mapped);
        my ($h,$t,$d)=(hit($a->{initialized}),map { $o->{$_}>0 ? 1:0 } qw(trace.either description.either));
        my ($v,$r,$u,$x,$b,$c,$f)=map {$a->{$_}>0 ? 1:0} @variants[0..6];
        my $diag=$h?'hit':$v?'value':$r?'receiver':$u?'deep':$x?'exact':$b?'call':$c?'long_call':'none';
        print join(',',$k,$wave,$kind,$gates{$k},$t,$d,@$a{@invariant},@$p{@variants},@$a{@variants},$diag),"\n" unless $group;
        my @stats=(1,@$a{qw(gold retrieved target_expr mapped)},$v,$r,$u,$x,$b,$c,$f,hit($a->{hard}),$h*(1-$f),
            $h,hit($a->{distance}),hit($a->{combined}),$gates{$k},$t,$d,
            $h||$r,$h||$u,$h||$u||$x||$t,$h||$u||$x||$d);
        die unless @stats==@counts;
        my @groups=('all',$wave,"cause/$kind","stage/$diag",$gates{$k}?'triggered':'other');
        push @groups,'outside' if $a->{outside};
        push @groups,'other_miss' if !$h && !$gates{$k};
        push @groups,'no_prior_target' unless $a->{retrieved};
        for my $g (@groups) {
            $summary{$g}[$_]+=$stats[$_] for 0..$#stats;
        }
    }
}
die if grep {scalar(keys %$_)!=118} \%reviews,\%obs,\%gates,\%seen;
if ($group) {
    print join(',','group',@counts),"\n";
    for my $g (sort keys %summary) {
        print join(',',$g,@{$summary{$g}}),"\n";
    }
}
