use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $data=index_by("results/channel-six.csv","issue");
my $review=index_by("fourteenth-reviews.csv","issue");
my $headers=index_by("results/header-bounds.csv","group");
my (%out,%projects);
my @modes=qw(log exception trace description);
my @columns=qw(reports prior matched prior_miss_match prior_or_match outside_match graph_or_prior new union eligible observed placebo_pairs placebo_matches);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth)) {
    my $t=$w eq 'fourteenth';
    my $set=$t ? 'fourteenth' : 'historical';
    for my $r (rows("whole/results/$w/all-audit.csv")) {
        next unless $r->{primary};
        my $q=$r->{issue};
        my $x=delete $data->{$q} or die $q;
        die "mismatch $q" unless $x->{repo} eq $r->{repo} && $x->{wave} eq $w && $r->{gold}==$x->{gold};
        die "unmapped $q" unless $x->{gold}==$r->{mapped};
        my $p=$r->{initialized}>0 && $r->{initialized}<=10;
        my $base=$p || $r->{deep_receiver_targets}>0;
        my $repo=$r->{repo};
        die "overlap $repo" unless ($projects{$repo}//=$w) eq $w;
        my @groups=($set,"project/$repo");
        push @groups,"$set/outside" if $r->{outside};
        if ($t) {
            my $tag=delete $review->{$q} or die "missing review $q";
            push @groups,"family/$tag->{hypothesis}";
        }
        for my $m (@modes) {
            my $hit=$x->{"$m.either"}>0;
            my $control=$x->{"$m.placebo"};
            die $q unless $x->{"$m.either"}<=$x->{gold} && $control<=$x->{peers};
            for my $g (@groups) {
                my $c=$out{$g}{$m}//={};
                $c->{reports}++;
                $c->{prior}+=$p;
                $c->{matched}+=$hit;
                $c->{prior_miss_match}+=!$p && $hit;
                $c->{prior_or_match}+=$p || $hit;
                $c->{outside_match}+=$hit && $r->{outside};
                $c->{graph_or_prior}+=$base;
                $c->{new}+=!$base && $hit;
                $c->{union}+=$base || $hit;
                $c->{eligible}+=$x->{peers}>0;
                $c->{observed}+=$hit && $x->{peers}>0;
                $c->{placebo_pairs}+=$x->{peers};
                $c->{placebo_matches}+=$control;
            }
        }
    }
}
die "unexpected reports" if keys %$data || keys %$review;
print join(',', 'group','evidence',@columns),"\n";
for my $g (sort keys %out) {
    for my $m (@modes) {
        my $c=$out{$g}{$m};
        if ($g eq "historical" || $g eq "fourteenth") {
            my $ref=$headers->{"$g.strict"};
            die "$g $m" if grep { $ref->{$_}!=$c->{$_} } qw(reports prior graph_or_prior);
        }
        die "$g $m" unless $c->{prior}+$c->{prior_miss_match}==$c->{prior_or_match}
            && $c->{graph_or_prior}+$c->{new}==$c->{union};
        print join(',', $g,$m,@$c{@columns}),"\n";
    }
}
