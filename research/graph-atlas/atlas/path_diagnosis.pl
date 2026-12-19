use strict;
use warnings;
use List::Util qw(sum);

sub rows {
    my ($path,$each) = @_;
    open my $h, '<', $path or die "$path $!";
    chomp(my $header=<$h>);
    my @cols=split /,/, $header;
    while (<$h>) {
        chomp;
        my @v=split /,/, $_, -1;
        die "$path line $." unless @v == @cols && !/"/;
        my %r;
        @r{@cols}=@v;
        $each->(\%r);
    }
    close $h or die $!;
}

sub hit { return $_[0] > 0 && $_[0] <= 10 }
my @graph = qw(repo unique outside parsed declarations decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess siteSource siteOther siteUncertain unvisitedSites gold retrieved declared_targets target_expr pool mapped values_targets receiver_targets deep_receiver_targets bothcall_targets hard_pool hard_targets);
my @edits = qw(any_edit insert_only reached_edit nearest_overlap shortest_overlap all_overlap);
my @ranks = qw(initialized distance combined hard);
my @modes = qw(base dispatch elements capture both);
print join(',',qw(issue wave hypothesis),@graph,@edits,qw(expanded_roots expanded_deep),@ranks,
    (map { ("$_.pool","$_.targets","$_.rank") } @modes), qw(history diagnosis)), "\n";
for my $wave (qw(ninth tenth)) {
    my $root="whole/results/$wave";
    my (%cases,%notes,%variants,%edit,%changes,%history,%all,%built);
    rows("$wave-reviews.csv",sub {
        my $r=shift;
        die if exists $notes{$r->{issue}};
        $notes{$r->{issue}}=$r->{hypothesis};
    });
    for my $pair (['prior-audit',\%cases],['all-audit',\%all],["$wave-history",\%history],['elements/build',\%built]) {
        my ($file,$out)=@$pair;
        rows("$root/$file.csv",sub {
            my $r=shift;
            my $k=$r->{issue};
            if (exists $r->{primary}) { die "$k scope" if !!$r->{primary} != !!$notes{$k} }
            return unless $notes{$k};
            die $k if exists $out->{$k};
            $out->{$k}=$r;
        });
        die $file unless keys %$out == keys %notes;
    }
    rows("$root/elements/ranks.csv",sub {
        my $r=shift;
        my ($k,$tag)=@$r{qw(issue mode)};
        die $k unless $notes{$k} && !$variants{$k}{$tag} && (grep { $tag eq $_ } @modes);
        die $k if !!hit($r->{rank}) != !!$r->{hit};
        $variants{$k}{$tag}=$r;
    });
    rows("$root/edit-sites.csv",sub {
        my $r=shift;
        my $k=$r->{issue};
        return unless $notes{$k} && $r->{view} eq 'prior';
        die $k if $changes{$k}{$r->{method}}++ || !$r->{mapped};
        $edit{$k}{$_}+=$r->{$_} for (@edits,'reachable');
    });
    die $wave unless keys %notes == ($wave eq 'ninth'?32:41);
    for my $k (sort keys %notes) {
        my ($p,$e,$m,$a,$h,$b)=($cases{$k},$edit{$k},$variants{$k},$all{$k},$history{$k},$built{$k});
        for my $col (qw(digest manifest parsed declarations gold pool mapped)) {
            die "$k $col" unless $p->{$col} eq $a->{$col};
        }
        die "$k snapshot" unless $b->{digest} eq $p->{digest} && $b->{manifest} eq $p->{manifest} &&
            $b->{parsed} == $p->{parsed} && $b->{methods} == $p->{declarations};
        die "$k pool" unless $h->{pool} == $p->{pool} && $h->{initialized} == $p->{initialized} &&
            $p->{gold} == $p->{mapped} && $p->{gold} == $p->{declared_targets} &&
            $p->{gold} == keys %{$changes{$k}} && $p->{gold} == $e->{any_edit} + $e->{insert_only};
        die "$k graph" unless $e->{reachable} == $p->{receiver_targets} &&
            keys %$m == @modes && $m->{base}{targets} == $p->{deep_receiver_targets};
        for my $tag (@modes) {
            my $v=$m->{$tag};
            die "$k $tag" unless $v->{targets} <= $p->{gold} && $v->{reached} <= $p->{pool} &&
                $v->{rank} > 0 && $v->{rank} <= $p->{pool} && $v->{targets} >= $m->{base}{targets};
        }
        my $stage=hit($p->{initialized}) ? 'prior_hit' :
            $e->{all_overlap} ? 'changed_line' :
            $e->{reached_edit} ? 'other_line' :
            $e->{reachable} ? 'insertion' :
            $p->{deep_receiver_targets} ? 'beyond_depth' :
            $m->{dispatch}{targets} ? 'dispatch' :
            $m->{both}{targets} ? 'container_or_capture' :
            $a->{deep_receiver_targets} ? 'expanded_only' :
            $p->{bothcall_targets} ? 'calls_only' : 'no_link';
        print join(',', $k,$wave,$notes{$k},@$p{@graph},@$e{@edits},@$a{qw(receiver_targets deep_receiver_targets)},
            @$p{@ranks},(map { @{$m->{$_}}{qw(reached targets rank)} } @modes),$h->{history},$stage), "\n";
    }
}
