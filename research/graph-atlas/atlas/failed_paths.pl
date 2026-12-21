use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $cases=@ARGV==1 && $ARGV[0] eq 'cases';
die 'expected no arguments or cases' if @ARGV && !$cases;
my @fields=qw(reports pool edits retrieved declared expr mapped value receiver deep hard initialized recovered
    hit_with_path hit_no_path miss_with_path miss_no_path callee caller mixed longer disconnected no_path_gained);
my $ref=index_by('results/path-ceiling.csv',qw(wave group base));
my (%seen,%totals);
sub hit {return 0+($_[0]>0 && $_[0]<=10)}
print join(',',qw(wave issue repo label initial recovered_rank route),@fields),"\n" if $cases;
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $reviews=index_by("$w-reviews.csv",'issue');
    my $ranks=index_by("whole/results/failure-signals/$w.csv",qw(issue base));
    for my $r (rows("whole/results/$w/all-audit.csv")) {
        next unless $r->{primary};
        my $k=$r->{issue};
        my $j=delete $reviews->{$k} or die "missing review $k";
        my $a=delete $ranks->{"$k/initialized"} or die "missing rank $k";
        die "$k scope" if $seen{$k}++ || !$r->{clean} || !$r->{strict} || $r->{frame_gold}
            || $a->{baseline}!=$r->{initialized} || !$j->{patch_observation};
        my ($from,$back,$both,$any)=map {0+($r->{$_.'_targets'}>0)} qw(calls backcall bothcall deep_bothcall);
        die "$k calls" if $from>$both || $back>$both || $both>$any;
        my $route=$from?'callee':$back?'caller':$both?'mixed':$any?'longer':'disconnected';
        my ($value,$receiver,$deep,$hard)=map {0+($r->{$_.'_targets'}>0)} qw(values receiver deep_receiver hard);
        my $prior=hit($r->{initialized});
        my $new=hit($a->{recovered});
        my $lost=!$prior && !$deep;
        my @n=(1,@$r{qw(pool gold retrieved declared_targets target_expr mapped)},$value,$receiver,$deep,$hard,$prior,$new,
            $prior && $deep,$prior && !$deep,!$prior && $deep,$lost,
            (map {$lost && $route eq $_} qw(callee caller mixed longer disconnected)),$lost && $new);
        @n=map {0+$_} @n;
        die "$k row" if @n!=@fields;
        my $label=$j->{hypothesis};
        print join(',',$w,$k,$r->{repo},$label,$r->{initialized},$a->{recovered},$route,@n),"\n" if $cases;
        for my $key ('all',"wave/$w","tag/$label","project/$r->{repo}") {
            my $s=$totals{$key}//={};
            $s->{$fields[$_]}+=$n[$_] for 0..$#n;
        }
    }
    die "extras $w" if keys %$reviews || grep {/\/initialized$/} keys %$ranks;
}
print join(',',qw(group),@fields),"\n" unless $cases;
for my $key (sort keys %totals) {
    my $s=$totals{$key};
    die "$key counts" unless $s->{hit_with_path}+$s->{hit_no_path}==$s->{initialized}
        && $s->{deep}+$s->{hit_no_path}+$s->{miss_no_path}==$s->{reports}
        && $s->{miss_with_path}+$s->{hit_with_path}==$s->{deep}
        && $s->{callee}+$s->{caller}+$s->{mixed}+$s->{longer}+$s->{disconnected}==$s->{miss_no_path};
    if ($key eq 'all' || $key=~m{^wave/}) {
        my $wave=$key eq 'all'?'pooled':substr($key,5);
        my $r=$ref->{"$wave/primary/initialized"};
        die "$wave totals" unless $r && $r->{reports}==$s->{reports}
            && $r->{hits}==$s->{initialized} && $r->{no_deep_miss}==$s->{miss_no_path}
            && $r->{deep_receiver_hit}==$s->{hit_with_path} && $r->{pool}==$s->{pool};
    }
    print join(',',$key,@$s{@fields}),"\n" unless $cases;
}
