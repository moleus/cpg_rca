use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use Digest::SHA;
chdir "$FindBin::Bin/.." or die $!;

sub digest {
    my ($h)=@_;
    my $sha=Digest::SHA->new(256);
    $sha->addfile($h);
    close $h or die "replay failed, status $? ($!)";
    return $sha->hexdigest;
}

sub compare {
    my ($table,$script,@args)=@_;
    open my $h,'<:raw',$table or die "$table $!";
    open my $p,'-|',$^X,"atlas/$script.pl",@args or die $!;
    is(digest($p),digest($h),$table);
}

for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth)) {
    my $folder="whole/results/$w";
    if ($w eq 'ninth') {
        compare("$folder/gate.csv",'ninth_gate',$folder,qw(prior all calibration));
    } else {
        compare("$folder/$w-gate.csv",'ninth_gate',"--$w",$folder,qw(prior all));
    }
}
for my $w (qw(thirteenth fourteenth fifteenth sixteenth seventeenth)) {
    compare("results/$w-stages.csv",'recent_stages',$w);
    compare("results/$w-witness.csv",'census_check',$w);
}
compare('results/original-strict.csv','original_review');
compare('results/remote-distance-cases.csv','remote_distance','cases');
compare('results/remote-distance.csv','remote_distance');
compare('results/explicit-groups.csv','explicit_groups');
compare('results/seventeenth-groups.csv','explicit_groups','--seventeenth');
compare('results/seventeenth-edits.csv','seventeenth_edits');
compare('results/seventeenth-lines.csv','line_only','seventeenth');
for my $w (qw(thirteenth fourteenth fifteenth sixteenth seventeenth)) {
    compare("results/frame-$w.csv",'frame_sensitivity',"results/wrapped-$w.csv");
}
compare('results/first-exit.csv','first_exit');
compare('results/first-exit-summary.csv','first_exit','--summary');
compare('results/endpoint-callers.csv','endpoint_callers');
compare('results/original-path-cases.csv','original_paths','--cases');
compare('results/original-path-groups.csv','original_paths');
compare('results/review-paths.csv','review_paths');
compare('results/wave-funnel.csv','wave_funnel');
compare('results/rank-limits.csv','check_rank_limits');
compare('results/edge-inventory.csv','edge_inventory');
compare('results/path-ceiling.csv','path_ceiling');
compare('results/failed-paths.csv','failed_paths');
compare('results/failed-cases.csv','failed_paths','cases');
compare('results/failure-signals.csv','failure_audit');
compare('results/order-support.csv','order_support');
open my $evaluation,'-|',$^X,'atlas/transfer_check.pl','evaluation' or die $!;
my @registered=grep {/^all,registered,/} <$evaluation>;
close $evaluation or die "evaluation failed";
is_deeply(\@registered,["all,registered,8,0,1,1,1,0,7\n"],'locked comparison, all difficult cases');
done_testing();
