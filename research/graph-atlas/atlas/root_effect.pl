use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $panel=shift//"strict";
die "panel" unless $panel=~/^(strict|nineteenth)$/;
my (%groups,%zero,%positive);
if ($panel eq "strict") {
    for my $r (rows("results/strict-depth.csv")) {
        $groups{$r->{wave}}{$r->{issue}}=$r->{group};
    }
} else {
    for my $e (rows("whole/results/nineteenth/evaluation/edits.csv")) {
        my $k=$e->{issue};
        die "invalid root $k" if $e->{role} && $e->{deep_bothcall}>0;
        $zero{$k}+=($e->{role}>0);
        $positive{$k}+=($e->{deep_bothcall}>0);
    }
    my $repo=index_by("results/next-projects.csv","repo");
    for my $kind ('','legacy-') {
        for my $r (rows("results/nineteenth-".$kind."pairs.csv")) {
            my $g=$kind?'legacy':$repo->{$r->{repo}}{scope} eq 'separate'?'separate':'related';
            $groups{nineteenth}{$r->{issue}}=$g;
        }
    }
}
my @same=qw(repo manifest parsed declarations gold retrieved mapped declared_targets target_expr pool unmatched);
my @measure=qw(anchors stack lines logMethods frameMethods deep_bothcall_targets deep_receiver_targets hard_targets hard);
my @extra=$panel eq 'strict'?():qw(call_roots call_including_roots);
print join(',',qw(wave issue group),@same,(map {"prior_$_"} @measure),@measure,@extra),"\n";
for my $w (sort keys %groups) {
    my $root="whole/results/$w";
    my $before=index_by("$root/prior-audit.csv",'issue');
    my $after=index_by("$root/all-audit.csv",'issue');
    for my $k (sort keys %{$groups{$w}}) {
        my ($p,$q)=($before->{$k},$after->{$k});
        die "case $k" unless $p && $q;
        for my $field (@same) {
            die "changed $k $field" unless $p->{$field} eq $q->{$field};
        }
        die "prior $k" if $p->{anchors}>6 || $p->{stack}>10 || $p->{lines}>0;
        for my $f (@measure) {
            die "missing $k $f" unless $p->{$f}=~/^\d+$/ && $q->{$f}=~/^\d+$/;
        }
        for my $f (qw(anchors stack logMethods frameMethods deep_receiver_targets)) {
            die "lost $k $f" if $q->{$f}<$p->{$f};
        }
        my $count=$q->{deep_bothcall_targets};
        my @calls;
        if (@extra) {
            die "different edit set $k" unless $count==($positive{$k}//0);
            my $roots=$zero{$k}//0;
            $count+=$roots;
            die "overflow $k" if $count>$q->{mapped};
            @calls=($roots,$count);
        }
        die "lost $k calls" if $count<$p->{deep_bothcall_targets};
        print join(',',$w,$k,$groups{$w}{$k},@$q{@same},@$p{@measure},@$q{@measure},@calls),"\n";
    }
}
