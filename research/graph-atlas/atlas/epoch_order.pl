use strict;
use warnings;
my $root=shift or die "expected mirror root\n";
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
open my $f,'<','results/original-pairs.csv' or die $!;
my @pins=grep {/^ZOOKEEPER-2307,/} <$f>;
die unless @pins==1;
chomp $pins[0];
my ($parent,$fix)=(split /,/,$pins[0])[6,7];
my $dir='zookeeper-server/src/main/java/org/apache/zookeeper/server/quorum';
sub git {
    open my $h,'-|','git','-C',"$root/zookeeper.git",@_ or die $!;
    local $/;
    my $data=<$h>;
    close $h or die "@_";
    return $data;
}
die unless git('rev-parse',"$fix^1") eq "$parent\n";
sub code {
    my ($rev,$file)=@_;
    my $src=git('show',"$rev:$dir/$file.java");
    $src=~s!//[^\n]*!!g;
    $src=~s!\s+!!g;
    return $src;
}
sub order {
    my ($src,$field)=@_;
    my $name=ucfirst($field).'Epoch';
    my $key=uc($field).'_EPOCH_FILENAME';
    my $store="writeLongToFile($key,e);";
    my $assign=$field.'Epoch=e;';
    my ($body)=$src=~/voidset\Q$name\E\(longe\)throwsIOException\{([^{}]*)\}/;
    die "$name setter" unless defined $body;
    return 'publish_first' if $body eq $assign.$store;
    return 'persist_first' if $body eq $store.$assign;
    die "Unsupported $name setter";
}
sub write_value {
    my ($state,$key,$order,$value,$fail)=@_;
    $state->{memory}{$key}=$value if $order eq 'publish_first';
    return 0 if $fail;
    $state->{disk}{$key}=$value;
    $state->{memory}{$key}=$value if $order eq 'persist_first';
    return 1;
}
print "version,order,fail_first,reload_on_retry,proposal,after_failure_memory,after_failure_disk,retry,restart_accepted,restart_current,rejected\n";
for my $rev ($parent,$fix) {
    my $version=$rev eq $parent ? 'parent':'fix';
    my $peer=code($rev,'QuorumPeer');
    my $learner=code($rev,'Learner');
    my $accepted=order($peer,'accepted');
    my $current=order($peer,'current');
    die unless $accepted eq $current && ($version eq 'parent')==($accepted eq 'publish_first');
    die unless $peer=~/acceptedEpoch=readLongFromFile\(ACCEPTED_EPOCH_FILENAME\);/
        && $peer=~/currentEpoch=readLongFromFile\(CURRENT_EPOCH_FILENAME\);/
        && $peer=~/if\(acceptedEpoch<currentEpoch\)\{thrownewIOException/
        && $peer=~/if\(acceptedEpoch==-1\)\{acceptedEpoch=readLongFromFile\(ACCEPTED_EPOCH_FILENAME\);\}returnacceptedEpoch;/
        && $learner=~/if\(newEpoch>self\.getAcceptedEpoch\(\)\)\{[^{}]*self\.setAcceptedEpoch\(newEpoch\);\}elseif\(newEpoch==self\.getAcceptedEpoch\(\)\)\{wrappedEpochBytes\.putInt\(-1\);\}/
        && $learner=~/self\.setCurrentEpoch\(newEpoch\);writeToTxnLog=true;/;
    for my $fail (0,1) {
        for my $reset (0,1) {
            for my $next (2,3) {
                my $s={memory=>{accepted=>1,current=>1},disk=>{accepted=>1,current=>1}};
                write_value($s,'accepted',$accepted,2,$fail);
                my ($mem,$disk)=($s->{memory}{accepted},$s->{disk}{accepted});
                $s->{memory}={%{$s->{disk}}} if $reset;
                my $retry=$next>$s->{memory}{accepted} ? 'write':'equal';
                write_value($s,'accepted',$accepted,$next,0) if $retry eq 'write';
                write_value($s,'current',$current,$next,0);
                my ($a,$c)=@{$s->{disk}}{qw(accepted current)};
                my $bad=0+($a<$c);
                die unless $bad==($version eq 'parent' && $fail && !$reset && $next==2);
                print join(',',$version,$accepted,$fail,$reset,$next,$mem,$disk,$retry,$a,$c,$bad),"\n";
            }
        }
    }
}
